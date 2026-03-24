"""Build resume export payload from saved version data and create a Google Doc (no LLM)."""

from __future__ import annotations

import asyncio
import html as html_lib
import logging
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.providers import google_docs_provider as gdocs
from app.config import get_settings
from app.schemas.export import ExportToDocsResponse
from app.services.application_service import get_application
from app.services.profile_service import get_profile
from app.services.version_service import get_version, get_role_metadata_from_bank, resolve_role_metadata
from app.utils.date_utils import date_range_sort_key, early_careers_year_label

log = logging.getLogger("resumeforge.resume_writer")


def _google_export_unavailable(exc: BaseException) -> ValueError:
    """User-facing error; route maps ValueError → 400 for export."""
    return ValueError(
        f"Google Docs export failed: {exc!s}. Check your network or reconnect Google in Settings → Integrations."
    )


def _sorted_selected_bullets(version) -> list:
    selected_list = sorted(
        version.selected_bullets,
        key=lambda x: (x.role_company, x.role_title, x.sort_order or 0),
    )
    grouped: dict[tuple[str, str], list] = defaultdict(list)
    for sb in selected_list:
        grouped[(sb.role_company, sb.role_title)].append(sb)

    def _role_sort_key(item):
        (company, title), bullets = item
        y, m = date_range_sort_key(bullets[0].date_range)
        return (y, m, company, title)

    out = []
    for (_c, _t), bullets in sorted(grouped.items(), key=_role_sort_key, reverse=True):
        out.extend(bullets)
    return out


def _selected_bullet_is_early(sb: Any, bank_map: dict[str, dict] | None) -> bool:
    """True if the source bank row is flagged early career.

    Prefer ``bank_map`` (same query used for export metadata) over ORM ``source_bullet``
    so we never miss the flag if the relationship is not loaded or out of sync.
    """
    bid = getattr(sb, "source_bullet_id", None) or ""
    row = (bank_map or {}).get(bid)
    if row is not None:
        return bool(row.get("early_career"))
    entry = getattr(sb, "source_bullet", None)
    if entry is not None:
        return bool(getattr(entry, "early_career", False))
    return False


def _visible_plain_from_bullet_html(raw: str) -> str:
    """Strip HTML / markdown wrappers to see if a bullet has printable content."""
    s = _HTML_TAG_RE.sub("", str(raw or ""))
    s = html_lib.unescape(s)
    return _strip_markdown_bold(s).strip()


def _condensed_line_keys_for_bullet(sb: Any, bank_map: dict[str, dict] | None) -> list[str]:
    """JSON keys used for ``condensed_lines`` / ``role_display_modes`` (company strings)."""
    keys: list[str] = []
    seen: set[str] = set()

    def add(k: str) -> None:
        k = (k or "").strip()
        if k and k not in seen:
            seen.add(k)
            keys.append(k)

    co, _, _, _, _ = resolve_role_metadata(sb, bank_map or {})
    add(co)
    add(getattr(sb, "role_company", None) or "")
    row = (bank_map or {}).get(getattr(sb, "source_bullet_id", None) or "")
    if isinstance(row, dict):
        add(str(row.get("company") or ""))
    return keys


def _condensed_line_for_keys(condensed_lines: dict, keys: list[str]) -> str:
    """Match version.condensed_lines keys case-insensitively (generation vs resolved company can differ)."""
    if not condensed_lines or not keys:
        return ""
    for k in keys:
        if not k:
            continue
        if k in condensed_lines:
            return str(condensed_lines[k] or "").strip()
    lower_index = {str(k).strip().lower(): str(v or "") for k, v in condensed_lines.items()}
    for k in keys:
        lk = (k or "").strip().lower()
        if lk and lk in lower_index:
            return lower_index[lk].strip()
    return ""


def _early_career_line_text(sb: Any, version: Any, bank_map: dict[str, dict] | None) -> str | None:
    """Text to show under Early Careers: condensed one-liner first, then rewritten/original, then bank text."""
    condensed_lines = getattr(version, "condensed_lines", None) or {}
    keys = _condensed_line_keys_for_bullet(sb, bank_map)
    condensed = _condensed_line_for_keys(condensed_lines, keys)
    if condensed and _visible_plain_from_bullet_html(condensed):
        return condensed

    rw = (getattr(sb, "rewritten_text", None) or "").strip()
    if rw and _visible_plain_from_bullet_html(rw):
        return rw
    og = (getattr(sb, "original_text", None) or "").strip()
    if og and _visible_plain_from_bullet_html(og):
        return og

    entry = getattr(sb, "source_bullet", None)
    if entry is not None:
        bt = (getattr(entry, "bullet_text", None) or "").strip()
        if bt and _visible_plain_from_bullet_html(bt):
            return bt
    return None


def _excluded_resume_position_keys(application: Any) -> set[tuple[str, str]]:
    raw = getattr(application, "resume_excluded_positions", None) or []
    keys: set[tuple[str, str]] = set()
    for row in raw:
        if isinstance(row, dict):
            c = str(row.get("company") or "").strip()
            t = str(row.get("job_title") or "").strip()
        else:
            c = str(getattr(row, "company", "") or "").strip()
            t = str(getattr(row, "job_title", "") or "").strip()
        keys.add((c, t))
    return keys


def _resume_omits_role(company: str, title: str, excluded: set[tuple[str, str]]) -> bool:
    return (company.strip(), title.strip()) in excluded


def _legacy_export_title(application: Any) -> str:
    return f"Resume — {application.company_name} — {application.role_title}"


def _sanitize_doc_title(s: str) -> str:
    """Strip characters unsafe for Drive / display; cap length elsewhere."""
    s = (s or "").strip()
    if not s:
        return ""
    # Remove path-like and control chars; keep angle brackets for unrecognized template tags
    s = re.sub(r'[:"/\\|?*\x00-\x1f]', "", s)
    return s.strip()


def _resolve_export_title_template(
    template: str | None,
    profile: Any,
    application: Any,
) -> str:
    """Replace placeholders and sanitize. Empty/missing template → legacy format."""
    legacy = _legacy_export_title(application)
    raw = (template or "").strip()
    if not raw:
        return legacy[:200]

    full_name = (getattr(profile, "full_name", None) or "").strip()
    parts = full_name.split() if full_name else []
    first_u = parts[0] if parts else ""
    last_u = " ".join(parts[1:]) if len(parts) > 1 else ""
    first_last_u = "_".join(p for p in parts if p)
    if first_last_u:
        first_last_u = first_last_u.upper()

    company = str(getattr(application, "company_name", "") or "").strip()
    role = str(getattr(application, "role_title", "") or "").strip()

    out = raw
    replacements: list[tuple[str, str]] = [
        ("<FirstName_LastName>", first_last_u),
        ("<JobRole>", role),
        ("<JOB_ROLE>", role),
        ("<Company>", company),
        ("<First>", first_u),
        ("<Last>", last_u),
    ]
    for key, val in replacements:
        out = out.replace(key, val)

    out = _sanitize_doc_title(out)
    if not out:
        return legacy[:200]
    return out[:200]


def build_export_assembly(
    profile: Any,
    application: Any,
    version: Any,
    bullets: list,
    bank_map: dict[str, dict] | None = None,
) -> dict[str, Any]:
    """Structured resume for DOCX template / plain-text Google Doc — from DB only."""
    tmpl = getattr(profile, "export_doc_title_template", None)
    title = _resolve_export_title_template(tmpl, profile, application)
    contact_parts = [p for p in [profile.location, profile.email, profile.phone, profile.linkedin_url] if p]
    header_lines = [profile.full_name, " | ".join(contact_parts)] if contact_parts else [profile.full_name]
    experience: list[dict[str, Any]] = []
    excluded_positions = _excluded_resume_position_keys(application)
    # Only explicit False turns off the Early Careers block; NULL/None must not (SQLite / legacy rows).
    include_early_block = getattr(application, "include_early_careers", True) is not False
    if include_early_block:
        early_list = [sb for sb in bullets if _selected_bullet_is_early(sb, bank_map)]
        main_list = [sb for sb in bullets if not _selected_bullet_is_early(sb, bank_map)]
    else:
        early_list = []
        main_list = list(bullets)

    grouped: dict[tuple[str, str], list] = defaultdict(list)
    for sb in main_list:
        rc, rt, _, _, _ = resolve_role_metadata(sb, bank_map or {})
        grouped[(rc, rt)].append(sb)

    def _role_sort_key(item):
        (company, title_k), bl = item
        y, m = date_range_sort_key(bl[0].date_range)
        return (y, m, company, title_k)

    for (company, title_k), bl in sorted(grouped.items(), key=_role_sort_key, reverse=True):
        if _resume_omits_role(company, title_k, excluded_positions):
            continue
        mode = bl[0].display_mode or "expanded"
        condensed = (version.condensed_lines or {}).get(company, "")
        if mode == "condensed" and condensed:
            exp_bullets = [condensed]
        elif mode == "condensed":
            exp_bullets = [b.rewritten_text.strip() for b in bl[:1] if b.rewritten_text.strip()]
        else:
            exp_bullets = [b.rewritten_text.strip() for b in bl if b.rewritten_text.strip()]
        _, _, rcity, rcountry, rprod = resolve_role_metadata(bl[0], bank_map or {})
        experience.append(
            {
                "company": company,
                "title": title_k,
                "city": rcity or "",
                "country": rcountry or "",
                "product": rprod or "",
                "date_range": bl[0].date_range or "",
                "bullets": exp_bullets,
            }
        )
    skills_out = []
    for cat in version.competencies or []:
        if isinstance(cat, dict) and not cat.get("omitted"):
            skills_out.append(
                {
                    "category": cat.get("category", "Skills"),
                    "skills_line": ", ".join(cat.get("skills") or []),
                }
            )

    early_careers: dict[str, Any] | None = None
    if early_list:
        sorted_early = sorted(
            early_list,
            key=lambda sb: date_range_sort_key(getattr(sb, "date_range", None)),
            reverse=True,
        )
        ec_lines: list[dict[str, str]] = []
        label_sources: list[Any] = []
        for sb in sorted_early:
            co, title_k, _, _, _ = resolve_role_metadata(sb, bank_map or {})
            text = _early_career_line_text(sb, version, bank_map)
            if not text:
                continue
            label_sources.append(sb)
            ec_lines.append({"title": title_k or "", "company": co or "", "text": text})
        if ec_lines:
            ylabel = early_careers_year_label([getattr(sb, "date_range", None) for sb in label_sources])
            heading = f"Early Careers ({ylabel})" if ylabel else "Early Careers"
            early_careers = {"heading": heading, "lines": ec_lines}

    return {
        "document_title": title[:200],
        "header_lines": header_lines,
        "summary": (version.summary_text or "").strip() or "Professional with experience relevant to the target role.",
        "experience": experience,
        "early_careers": early_careers,
        "skills": skills_out,
    }


_HTML_TAG_RE = re.compile(r"</?[a-zA-Z][^>]*>")
# Block/wrapper tags from TipTap etc. that would display as literal text when escaped
_BLOCK_TAG_RE = re.compile(r"</?(?:p|div|span)(?:\s[^>]*)?>", re.IGNORECASE)
_MD_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")


def _strip_block_tags_preserve_inline(text: str) -> str:
    """Remove <p>, <div>, <span> etc. so they don't show as literal text; keep <strong>, <b>, <em>."""
    return _BLOCK_TAG_RE.sub("", str(text or "")).strip()


def _escape_allow_strong(text: str) -> str:
    """Escape HTML for safety but preserve <strong> and </strong> so bold renders in PDF preview."""
    escaped = html_lib.escape(str(text or ""), quote=False)
    return escaped.replace("&lt;strong&gt;", "<strong>").replace("&lt;/strong&gt;", "</strong>")


def _strip_markdown_bold(text: str) -> str:
    """Remove ** markers, leaving plain text."""
    return _MD_BOLD_RE.sub(r"\1", text)


def normalize_skills_mode(skills_mode: str | None) -> str:
    """Export / preview skills policy: keep | fill | skip."""
    s = (skills_mode or "keep").strip().lower()
    return s if s in ("keep", "fill", "skip") else "keep"


def first_docx_template_file(data_dir: Path) -> Path | None:
    """First .docx under ``data_dir/templates`` (sorted name), same source as Google export."""
    template_dir = data_dir / "templates"
    if not template_dir.is_dir():
        return None
    for f in sorted(template_dir.iterdir()):
        if f.suffix.lower() == ".docx" and f.is_file():
            return f
    return None


def keep_skills_from_template_file(skills_mode: str, template_file: Path | None) -> list[dict[str, str]]:
    """For ``keep`` mode, return skills rows read from the template DOCX; otherwise []."""
    if normalize_skills_mode(skills_mode) != "keep":
        return []
    if not template_file or not template_file.is_file():
        return []
    try:
        from app.providers.docx_template_filler import extract_template_skills_from_docx

        return extract_template_skills_from_docx(template_file)
    except Exception as e:
        log.warning("Could not read skills from template %s: %s", template_file, e)
        return []


def structured_to_plain_text(
    assembly: dict[str, Any],
    *,
    skills_mode: str = "keep",
    keep_template_skills: list[dict[str, str]] | None = None,
) -> str:
    parts: list[str] = []
    for line in assembly.get("header_lines") or []:
        if line:
            parts.append(str(line).strip())
    parts.append("")
    parts.append("PROFESSIONAL SUMMARY")
    parts.append("")
    summary = _HTML_TAG_RE.sub("", str(assembly.get("summary") or "")).strip()
    summary = _strip_markdown_bold(summary)
    parts.append(summary)
    parts.append("")
    parts.append("PROFESSIONAL EXPERIENCE")
    parts.append("")
    for exp in assembly.get("experience") or []:
        if not isinstance(exp, dict):
            continue
        city = exp.get("city", "")
        country = exp.get("country", "")
        location = ", ".join(p for p in [city, country] if p)
        company_parts = [p for p in [exp.get("company", ""), location, exp.get("date_range", "")] if p]
        company_line = " | ".join(company_parts)
        if company_line:
            parts.append(company_line)
        title = exp.get("title", "")
        product = exp.get("product", "")
        role_line = f"{title} \u2013 {product}" if title and product else title
        if role_line:
            parts.append(role_line)
        for b in exp.get("bullets") or []:
            if b:
                parts.append(f"\u2022 {_strip_markdown_bold(str(b).strip())}")
        parts.append("")
    ec = assembly.get("early_careers")
    if ec and isinstance(ec, dict):
        heading = str(ec.get("heading") or "").strip()
        lines = ec.get("lines") or []
        if heading and lines:
            parts.append(heading)
            parts.append("")
            for ln in lines:
                if not isinstance(ln, dict):
                    continue
                title = str(ln.get("title") or "").strip()
                co = str(ln.get("company") or "").strip()
                raw = str(ln.get("text") or "").strip()
                body = _strip_markdown_bold(_HTML_TAG_RE.sub("", raw)).strip()
                if not body:
                    continue
                prefix = ", ".join(p for p in [title, co] if p)
                line_out = f"{prefix}: {body}" if prefix else body
                parts.append(f"\u2022 {line_out}")
            parts.append("")
    mode = normalize_skills_mode(skills_mode)
    if mode == "fill":
        parts.append("SKILLS & COMPETENCIES")
        parts.append("")
        for sk in assembly.get("skills") or []:
            if not isinstance(sk, dict):
                continue
            cat = sk.get("category", "")
            line = sk.get("skills_line", "")
            if cat:
                parts.append(str(cat))
            if line:
                parts.append(str(line))
            parts.append("")
    elif mode == "keep" and keep_template_skills is not None and keep_template_skills:
        parts.append("SKILLS & COMPETENCIES")
        parts.append("")
        for sk in keep_template_skills:
            if not isinstance(sk, dict):
                continue
            cat = sk.get("category", "")
            line = sk.get("skills_line", "")
            if cat:
                parts.append(str(cat))
            if line:
                parts.append(str(line))
            parts.append("")
    return "\n".join(parts).strip() + "\n"


def assembly_to_print_html(
    assembly: dict[str, Any],
    *,
    skills_mode: str = "keep",
    keep_template_skills: list[dict[str, str]] | None = None,
) -> str:
    """Single-page HTML for browser preview and Print → Save as PDF (same data as Google export)."""

    def esc(x: Any) -> str:
        return html_lib.escape(str(x), quote=False)

    doc_title = esc(assembly.get("document_title") or "Resume")
    chunks: list[str] = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8"/>',
        '<meta name="viewport" content="width=device-width, initial-scale=1"/>',
        f"<title>{doc_title}</title>",
        "<style>",
        "body{font-family:Georgia,'Times New Roman',serif;max-width:720px;margin:24px auto;padding:0 16px;color:#111;font-size:11pt;line-height:1.4;}",
        "h1{font-size:18pt;margin:0 0 4px;text-align:center;font-weight:700;}",
        ".contact{text-align:center;color:#333;font-size:10pt;margin-bottom:16px;}",
        "h2{font-size:11pt;font-weight:700;margin:20px 0 8px;padding-bottom:3px;border-bottom:1px solid #222;}",
        ".summary{margin:0 0 12px;white-space:pre-wrap;}",
        ".role-header{font-weight:700;margin-top:12px;}",
        ".role-sub{font-style:italic;margin:0 0 6px;color:#333;}",
        "ul{margin:4px 0 14px;padding-left:1.2em;}",
        "li{margin-bottom:4px;}",
        ".skill-cat{font-weight:700;margin-top:8px;}",
        ".skill-preview-note{font-style:italic;color:#444;font-size:10pt;margin:6px 0 0;}",
        ".hint{margin-top:28px;font-size:9pt;color:#666;}",
        "@media print{.hint,.noprint{display:none!important;}body{margin:0;max-width:none;padding:12px;}}",
        "</style>",
        "</head>",
        "<body>",
    ]
    header_lines = assembly.get("header_lines") or []
    if header_lines:
        chunks.append(f"<h1>{esc(header_lines[0])}</h1>")
        if len(header_lines) > 1:
            chunks.append(f'<div class="contact">{esc(header_lines[1])}</div>')
    summary_text = _strip_block_tags_preserve_inline(str(assembly.get("summary") or ""))
    summary_text = _strip_markdown_bold(summary_text).strip()
    chunks.append("<h2>Professional summary</h2>")
    chunks.append(f'<p class="summary">{_escape_allow_strong(summary_text)}</p>')
    chunks.append("<h2>Professional experience</h2>")
    for exp in assembly.get("experience") or []:
        if not isinstance(exp, dict):
            continue
        city = exp.get("city", "")
        country = exp.get("country", "")
        location = ", ".join(p for p in [city, country] if p)
        company_parts = [p for p in [exp.get("company", ""), location, exp.get("date_range", "")] if p]
        company_line = " | ".join(str(p) for p in company_parts)
        if company_line:
            chunks.append(f'<div class="role-header">{esc(company_line)}</div>')
        title = exp.get("title", "")
        product = exp.get("product", "")
        role_line = f"{title} \u2013 {product}" if title and product else title
        if role_line:
            chunks.append(f'<div class="role-sub">{esc(role_line)}</div>')
        bullets = exp.get("bullets") or []
        if bullets:
            chunks.append("<ul>")
            for b in bullets:
                if b:
                    bt = _strip_block_tags_preserve_inline(str(b).strip())
                    bt = _strip_markdown_bold(bt)
                    chunks.append(f"<li>{_escape_allow_strong(bt)}</li>")
            chunks.append("</ul>")
    ec = assembly.get("early_careers")
    if ec and isinstance(ec, dict):
        heading = str(ec.get("heading") or "").strip()
        lines = ec.get("lines") or []
        if heading and lines:
            chunks.append(f'<h3 class="role-header">{esc(heading)}</h3>')
            chunks.append("<ul>")
            for ln in lines:
                if not isinstance(ln, dict):
                    continue
                title = str(ln.get("title") or "").strip()
                co = str(ln.get("company") or "").strip()
                raw = _strip_block_tags_preserve_inline(str(ln.get("text") or ""))
                body = _strip_markdown_bold(raw).strip()
                if not body:
                    continue
                prefix = ", ".join(p for p in [title, co] if p)
                line_out = f"{prefix}: {body}" if prefix else body
                chunks.append(f"<li>{_escape_allow_strong(line_out)}</li>")
            chunks.append("</ul>")
    mode = normalize_skills_mode(skills_mode)
    if mode == "fill":
        chunks.append("<h2>Skills &amp; competencies</h2>")
        for sk in assembly.get("skills") or []:
            if not isinstance(sk, dict):
                continue
            cat = sk.get("category", "")
            line = sk.get("skills_line", "")
            if cat:
                chunks.append(f'<div class="skill-cat">{esc(cat)}</div>')
            if line:
                chunks.append(f"<p>{esc(line)}</p>")
    elif mode == "keep" and keep_template_skills is not None:
        chunks.append("<h2>Skills &amp; competencies</h2>")
        if keep_template_skills:
            for sk in keep_template_skills:
                if not isinstance(sk, dict):
                    continue
                cat = sk.get("category", "")
                line = sk.get("skills_line", "")
                if cat:
                    chunks.append(f'<div class="skill-cat">{esc(cat)}</div>')
                if line:
                    chunks.append(f"<p>{esc(line)}</p>")
        else:
            chunks.append(
                '<p class="skill-preview-note">This section matches your Word template. '
                "Add a <code>.docx</code> resume template under <code>data/templates</code> to preview "
                "template skills here, or choose <strong>Generate with AI</strong> to preview curated competencies.</p>"
            )
    chunks.append(
        '<p class="hint noprint">Use <strong>Print</strong> → <strong>Save as PDF</strong> for a PDF. '
        "This uses the same resume content as Google Docs export (no Google sign-in needed).</p>"
    )
    chunks.append("</body></html>")
    return "".join(chunks)


async def html_preview_for_version(
    db: AsyncSession,
    application_id: str,
    version_id: str,
    *,
    skills_mode: str = "keep",
) -> str:
    version = await get_version(db, application_id, version_id)
    if not version:
        raise LookupError("Version not found")
    if not version.selected_bullets:
        raise ValueError("This version has no selected bullets to export.")
    source_ids = [sb.source_bullet_id for sb in version.selected_bullets]
    bank_map = await get_role_metadata_from_bank(db, source_ids)
    application = await get_application(db, application_id)
    if not application:
        raise LookupError("Application not found")
    profile = await get_profile(db)
    if not profile:
        raise ValueError("Profile required to export a resume.")
    bullets = _sorted_selected_bullets(version)
    assembly = build_export_assembly(profile, application, version, bullets, bank_map)
    settings = get_settings()
    mode = normalize_skills_mode(skills_mode)
    keep_sk: list[dict[str, str]] | None = None
    if mode == "keep":
        tf = first_docx_template_file(settings.data_dir)
        keep_sk = keep_skills_from_template_file(skills_mode, tf)
    return assembly_to_print_html(assembly, skills_mode=mode, keep_template_skills=keep_sk)


async def export_version_to_google_docs(
    db: AsyncSession,
    application_id: str,
    version_id: str,
    *,
    skills_mode: str = "keep",
) -> ExportToDocsResponse:
    settings = get_settings()
    skills_mode = normalize_skills_mode(skills_mode)

    version = await get_version(db, application_id, version_id)
    if not version:
        raise LookupError("Version not found")

    if not version.selected_bullets:
        raise ValueError("This version has no selected bullets to export.")

    source_ids = [sb.source_bullet_id for sb in version.selected_bullets]
    bank_map = await get_role_metadata_from_bank(db, source_ids)

    application = await get_application(db, application_id)
    if not application:
        raise LookupError("Application not found")

    profile = await get_profile(db)
    if not profile:
        raise ValueError("Profile required to export a resume.")

    creds = gdocs.load_credentials(settings)
    if not creds:
        raise ValueError(
            "Google account not connected. Open Settings → Integrations and connect Google."
        )

    bullets = _sorted_selected_bullets(version)
    assembly = build_export_assembly(profile, application, version, bullets, bank_map)

    doc_title = str(assembly.get("document_title") or "").strip()
    if not doc_title:
        doc_title = _legacy_export_title(application)
    doc_title = doc_title[:200]

    template_file = first_docx_template_file(settings.data_dir)

    if template_file and template_file.is_file():
        try:
            from app.providers.docx_template_filler import fill_template

            docx_bytes = fill_template(template_file, assembly, profile, skills_mode=skills_mode)
            try:
                doc_id, url = await asyncio.to_thread(
                    gdocs.upload_docx_as_google_doc,
                    creds,
                    doc_title,
                    docx_bytes,
                )
            except Exception as e:
                log.warning("Template-based export failed, falling back to plain text: %s", e)
                kt = (
                    keep_skills_from_template_file(skills_mode, template_file)
                    if normalize_skills_mode(skills_mode) == "keep"
                    else None
                )
                body = structured_to_plain_text(
                    assembly, skills_mode=skills_mode, keep_template_skills=kt
                )
                try:
                    doc_id, url = await asyncio.to_thread(
                        gdocs.create_document_with_body,
                        creds,
                        doc_title,
                        body,
                    )
                except Exception as e2:
                    raise _google_export_unavailable(e2) from e2
        except ValueError:
            raise
        except Exception as e:
            log.warning("Template-based export failed, falling back to plain text: %s", e)
            kt = (
                keep_skills_from_template_file(skills_mode, template_file)
                if normalize_skills_mode(skills_mode) == "keep"
                else None
            )
            body = structured_to_plain_text(
                assembly, skills_mode=skills_mode, keep_template_skills=kt
            )
            try:
                doc_id, url = await asyncio.to_thread(
                    gdocs.create_document_with_body,
                    creds,
                    doc_title,
                    body,
                )
            except Exception as e2:
                raise _google_export_unavailable(e2) from e2
    else:
        log.info(
            "No .docx template found in %s, using plain text export",
            settings.data_dir / "templates",
        )
        kt = (
            keep_skills_from_template_file(skills_mode, None)
            if normalize_skills_mode(skills_mode) == "keep"
            else None
        )
        body = structured_to_plain_text(
            assembly, skills_mode=skills_mode, keep_template_skills=kt
        )
        try:
            doc_id, url = await asyncio.to_thread(
                gdocs.create_document_with_body,
                creds,
                doc_title,
                body,
            )
        except Exception as e:
            raise _google_export_unavailable(e) from e

    version.export_doc_url = url
    await db.flush()
    await db.refresh(version)

    return ExportToDocsResponse(doc_url=url, document_id=doc_id)
