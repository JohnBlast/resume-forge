"""Fill a .docx resume template with structured assembly data and return bytes."""

from __future__ import annotations

import copy
import html as html_module
import logging
import re as _re
from io import BytesIO
from pathlib import Path
from typing import Any

from docx import Document
from lxml import etree

log = logging.getLogger("resumeforge.docx_template_filler")

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

_HTML_TAG_RE = _re.compile(r"</?[a-zA-Z][^>]*>")
_BULLET_PREFIX_RE = _re.compile(r"^[\u2022\u25aa\u25cf\u25e6\u2023\u2043•▪▸►\-]\s*")
_MD_BOLD_RE = _re.compile(r"\*\*(.+?)\*\*")


def _clean_text(text: str) -> str:
    """Strip HTML tags and normalize whitespace."""
    text = _HTML_TAG_RE.sub("", text)
    return text.strip()


def _prepare_text_for_bold_runs(text: str) -> str:
    """Turn HTML bold into **segments**, strip other tags — for _set_run_text_with_bold."""
    if not text:
        return ""
    t = html_module.unescape(str(text))
    t = _re.sub(r"</p>\s*<p[^>]*>", " ", t, flags=_re.IGNORECASE)
    t = _re.sub(r"<br\s*/?>", " ", t, flags=_re.IGNORECASE)
    t = _re.sub(
        r"<strong[^>]*>([\s\S]*?)</strong>",
        lambda m: f"**{m.group(1)}**",
        t,
        flags=_re.IGNORECASE,
    )
    t = _re.sub(
        r"<b[^>]*>([\s\S]*?)</b>",
        lambda m: f"**{m.group(1)}**",
        t,
        flags=_re.IGNORECASE,
    )
    t = _HTML_TAG_RE.sub("", t)
    return " ".join(t.split()).strip()


def _clean_bullet(text: str) -> str:
    """Normalize bullet text for DOCX: preserve **bold** from HTML or markdown; strip list prefix."""
    text = _prepare_text_for_bold_runs(text)
    text = _BULLET_PREFIX_RE.sub("", text)
    return text.strip()


def _set_run_text(paragraph, text: str) -> None:
    """Replace all run text in a paragraph while preserving the first run's formatting.

    Handles runs containing multiple <w:t> and <w:tab> elements by clearing all
    content elements from the first run and inserting a single <w:t>.
    """
    runs = paragraph.findall(f"{{{W_NS}}}r")
    if not runs:
        return
    first_run = runs[0]
    # Remove all content elements (t, tab, br, etc.) from first run, keep rPr
    for child in list(first_run):
        tag = etree.QName(child.tag).localname
        if tag != "rPr":
            first_run.remove(child)
    # Insert single <w:t> with the new text
    t_elem = etree.SubElement(first_run, f"{{{W_NS}}}t")
    t_elem.text = text
    t_elem.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    # Remove subsequent runs
    for run in runs[1:]:
        paragraph.remove(run)


def _remove_bold(paragraph) -> None:
    """Remove bold formatting from all runs in a paragraph element."""
    for run in paragraph.findall(f"{{{W_NS}}}r"):
        rpr = run.find(f"{{{W_NS}}}rPr")
        if rpr is not None:
            for tag in ("b", "bCs"):
                elem = rpr.find(f"{{{W_NS}}}{tag}")
                if elem is not None:
                    rpr.remove(elem)


def _parse_markdown_bold(text: str) -> list[tuple[str, bool]]:
    """Split text into segments of (content, is_bold).

    E.g. "**Launched** Mosaic Scout by **~70%**"
    → [("Launched", True), (" Mosaic Scout by ", False), ("~70%", True)]
    """
    segments: list[tuple[str, bool]] = []
    last_end = 0
    for m in _MD_BOLD_RE.finditer(text):
        if m.start() > last_end:
            segments.append((text[last_end : m.start()], False))
        segments.append((m.group(1), True))
        last_end = m.end()
    if last_end < len(text):
        segments.append((text[last_end:], False))
    return segments


def strip_markdown_bold(text: str) -> str:
    """Remove ** markers, leaving plain text."""
    return _MD_BOLD_RE.sub(r"\1", text)


def _set_run_text_with_bold(paragraph, text: str) -> None:
    """Replace paragraph content with text, rendering **bold** as actual bold runs.

    If no markdown bold markers are found, falls back to plain single-run insertion.
    """
    segments = _parse_markdown_bold(text)
    runs = paragraph.findall(f"{{{W_NS}}}r")
    if not runs:
        return

    first_run = runs[0]
    # Grab the base rPr from the first run (font, size, etc.)
    base_rpr = first_run.find(f"{{{W_NS}}}rPr")
    base_rpr_xml = copy.deepcopy(base_rpr) if base_rpr is not None else None

    # Remove all existing runs
    for run in runs:
        paragraph.remove(run)

    # Create new runs for each segment
    for content, is_bold in segments:
        if not content:
            continue
        run_elem = etree.SubElement(paragraph, f"{{{W_NS}}}r")
        # Copy base formatting
        if base_rpr_xml is not None:
            rpr = copy.deepcopy(base_rpr_xml)
        else:
            rpr = etree.SubElement(run_elem, f"{{{W_NS}}}rPr")
        if is_bold:
            # Add bold elements
            if rpr.find(f"{{{W_NS}}}b") is None:
                etree.SubElement(rpr, f"{{{W_NS}}}b")
            if rpr.find(f"{{{W_NS}}}bCs") is None:
                etree.SubElement(rpr, f"{{{W_NS}}}bCs")
        else:
            # Ensure no bold
            for tag in ("b", "bCs"):
                elem = rpr.find(f"{{{W_NS}}}{tag}")
                if elem is not None:
                    rpr.remove(elem)
        # rPr must be first child of run
        run_elem.insert(0, rpr)
        t_elem = etree.SubElement(run_elem, f"{{{W_NS}}}t")
        t_elem.text = content
        t_elem.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")


def _normalize_spacing(paragraph) -> None:
    """Set consistent single-line spacing matching the template: after=0, line=240.

    Does NOT set contextualSpacing — Google Docs interprets it differently from Word
    and can add unwanted extra paragraph spacing to non-list paragraphs.
    """
    ppr = paragraph.find(f"{{{W_NS}}}pPr")
    if ppr is None:
        ppr = etree.SubElement(paragraph, f"{{{W_NS}}}pPr")
        paragraph.insert(0, ppr)
    spacing = ppr.find(f"{{{W_NS}}}spacing")
    if spacing is None:
        spacing = etree.SubElement(ppr, f"{{{W_NS}}}spacing")
    spacing.set(f"{{{W_NS}}}after", "0")
    spacing.set(f"{{{W_NS}}}line", "240")
    spacing.set(f"{{{W_NS}}}lineRule", "auto")
    # Remove before if set (will be explicitly set only where needed)
    if f"{{{W_NS}}}before" in spacing.attrib:
        del spacing.attrib[f"{{{W_NS}}}before"]
    # Remove contextualSpacing if present — causes issues in Google Docs
    ctx = ppr.find(f"{{{W_NS}}}contextualSpacing")
    if ctx is not None:
        ppr.remove(ctx)


def _change_bullet_char(doc) -> None:
    """Change the bullet character in ilvl=0 numbering definitions from ▪ to ●.

    Swaps the small square (U+25AA) for a black circle (U+25CF) — the same
    character the user confirmed looks correct in Google Docs.  Keeps the
    existing Noto Sans Symbols font which already renders ● properly.
    Only touches ilvl=0 (the level actually used by resume bullets).
    """
    numbering_part = doc.part.numbering_part
    if numbering_part is None:
        return
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    for lvl in numbering_part.element.iter(f"{{{ns}}}lvl"):
        if lvl.get(f"{{{ns}}}ilvl") != "0":
            continue
        lvl_text = lvl.find(f"{{{ns}}}lvlText")
        if lvl_text is not None and lvl_text.get(f"{{{ns}}}val") == "\u25aa":
            lvl_text.set(f"{{{ns}}}val", "\u25cf")


def _clone_paragraph(template_element) -> Any:
    """Deep-copy a paragraph XML element."""
    return copy.deepcopy(template_element)


def _find_paragraph_index(paragraphs: list, text_contains: str) -> int | None:
    """Find the first paragraph whose text contains the given string."""
    for i, para in enumerate(paragraphs):
        if text_contains.lower() in para.text.lower():
            return i
    return None


def _remove_paragraphs(doc_body, start_idx: int, count: int, paragraphs: list) -> None:
    """Remove `count` paragraph elements from the document body starting at start_idx."""
    for i in range(count):
        idx = start_idx + i
        if idx < len(paragraphs):
            elem = paragraphs[idx]._element
            doc_body.remove(elem)


def extract_template_skills_from_docx(template_path: Path | str) -> list[dict[str, str]]:
    """
    Read the skills table (second document table, same convention as fill_template) into
    category / skills_line pairs for HTML preview when export mode is "keep from template".
    """
    doc = Document(str(template_path))
    if len(doc.tables) < 2:
        return []
    table = doc.tables[1]
    out: list[dict[str, str]] = []
    for row in table.rows:
        if len(row.cells) < 2:
            continue
        left = [_clean_text(p.text) for p in row.cells[0].paragraphs if _clean_text(p.text)]
        right = [_clean_text(p.text) for p in row.cells[1].paragraphs if _clean_text(p.text)]
        n = max(len(left), len(right), 1)
        for i in range(n):
            cat = left[i] if i < len(left) else ""
            line = right[i] if i < len(right) else ""
            if cat or line:
                out.append({"category": cat, "skills_line": line})
    return out


def fill_template(
    template_path: Path | str,
    assembly: dict[str, Any],
    profile: Any,
    *,
    skills_mode: str = "keep",
) -> bytes:
    """
    Open a .docx template, fill it with resume data, and return the resulting
    document as bytes suitable for uploading to Google Drive.

    Template structure (from inspection):
      Table 0: Header (name, location, contact)
      Para 2: Title line (e.g. "Senior Product Manager")
      Para 4: <Summary>
      Para 6: "Professional Experience" heading
      Para 8-10: First role block (company, role, bullet)
      Para 11: Separator
      Para 12-14: Second role block
      Para 15: Separator
      Para 16: "Core Competencies & Skills" heading
      Table 1: Skills table (categories left, skills right)
      Para 19+: Education (preserved as-is)
    """
    doc = Document(str(template_path))
    _change_bullet_char(doc)
    paragraphs = doc.paragraphs
    experience = assembly.get("experience") or []
    early_careers = assembly.get("early_careers")
    skills = assembly.get("skills") or []

    # --- 1. Fill header table (Table 0) ---
    if doc.tables:
        header_table = doc.tables[0]
        cell = header_table.rows[0].cells[0]
        cell_paras = cell.paragraphs

        # Para 0: Full name
        if len(cell_paras) > 0:
            _set_run_text(cell_paras[0]._element, profile.full_name or "")

        # Para 1: Location
        if len(cell_paras) > 1:
            _set_run_text(cell_paras[1]._element, profile.location or "")

        # Para 2: Contact line — M: <Phone> | E: <Email> | <LinkedIn>
        if len(cell_paras) > 2:
            contact_parts = []
            if profile.phone:
                contact_parts.append(f"M: {profile.phone}")
            if profile.email:
                contact_parts.append(f"E: {profile.email}")
            if profile.linkedin_url:
                contact_parts.append(profile.linkedin_url)
            contact_line = " | ".join(contact_parts)
            _set_run_text(cell_paras[2]._element, contact_line)

    # --- 2. Fill running header ---
    for section in doc.sections:
        header = section.header
        if header and header.paragraphs:
            parts = []
            if profile.full_name:
                parts.append(f"{profile.full_name}, Resume")
            if profile.phone:
                parts.append(f"M: {profile.phone}")
            if profile.email:
                parts.append(f"E: {profile.email}")
            header_text = "\t".join(parts)
            _set_run_text(header.paragraphs[0]._element, header_text)

    # --- 3. Fill summary (find paragraph containing <Summary>) ---
    summary_idx = _find_paragraph_index(paragraphs, "<Summary>")
    if summary_idx is not None:
        summary_text = _prepare_text_for_bold_runs(str(assembly.get("summary") or ""))
        if summary_text:
            _set_run_text_with_bold(paragraphs[summary_idx]._element, summary_text)

    # --- 4. Fill experience section ---
    # Find "Professional Experience" heading
    exp_heading_idx = _find_paragraph_index(paragraphs, "Professional Experience")
    # Find "Core Competencies" heading (marks end of experience section)
    comp_heading_idx = _find_paragraph_index(paragraphs, "Core Competencies")

    if exp_heading_idx is not None and comp_heading_idx is not None:
        # Save the template paragraphs for cloning (first role block: company, role, bullet)
        # These are at exp_heading_idx+2, +3, +4 (after heading + blank)
        first_block_start = exp_heading_idx + 2
        if first_block_start + 2 < len(paragraphs):
            company_template = copy.deepcopy(paragraphs[first_block_start]._element)
            role_template = copy.deepcopy(paragraphs[first_block_start + 1]._element)
            bullet_template = copy.deepcopy(paragraphs[first_block_start + 2]._element)
            # Also save the blank separator
            sep_idx = first_block_start + 3
            if sep_idx < len(paragraphs):
                separator_template = copy.deepcopy(paragraphs[sep_idx]._element)
            else:
                separator_template = copy.deepcopy(paragraphs[first_block_start - 1]._element)
        else:
            log.warning("Template experience block not found at expected position")
            return _save_doc(doc)

        # Remove all paragraphs between "Professional Experience" heading + blank and
        # "Core Competencies" heading
        doc_body = doc.element.body
        # Collect elements to remove (everything between exp_heading+1 and comp_heading-1)
        remove_start = exp_heading_idx + 1  # the blank after heading
        remove_end = comp_heading_idx  # exclusive — don't remove comp heading
        elements_to_remove = []
        for i in range(remove_start, remove_end):
            if i < len(paragraphs):
                elements_to_remove.append(paragraphs[i]._element)

        for elem in elements_to_remove:
            try:
                doc_body.remove(elem)
            except ValueError:
                pass

        # Insert new experience content before the "Core Competencies" heading
        # After removal, the comp heading is now right after the exp heading
        # We need to find it again in the element tree
        comp_heading_elem = None
        for p in doc_body.iterchildren(f"{{{W_NS}}}p"):
            t_texts = [t.text or "" for t in p.iter(f"{{{W_NS}}}t")]
            if "core competencies" in " ".join(t_texts).lower():
                comp_heading_elem = p
                break

        if comp_heading_elem is None:
            log.warning("Could not relocate Core Competencies heading after cleanup")
            return _save_doc(doc)

        # Keep Word's numPr numbering on bullets (proper indent/alignment).
        # The bullet CHARACTER is changed from ▪ to • via _change_bullet_char().
        # The template uses BLANK SEPARATOR paragraphs between roles.
        insert_before = comp_heading_elem
        for role_idx, exp in enumerate(experience):
            if not isinstance(exp, dict):
                continue

            company = exp.get("company", "")
            city = exp.get("city", "")
            country = exp.get("country", "")
            product = exp.get("product", "")
            date_range = exp.get("date_range", "")
            title = exp.get("title", "")
            bullets_data = exp.get("bullets") or []

            # Company line: Company | City, Country | Date Range
            location = ", ".join(p for p in [city, country] if p)
            company_parts = [p for p in [company, location, date_range] if p]
            company_text = " | ".join(company_parts)

            # Role line: Title – Product
            role_text = f"{title} \u2013 {product}" if title and product else title

            # Insert blank separator paragraph before each role (matching template)
            sep_p = _clone_paragraph(separator_template)
            _normalize_spacing(sep_p)
            insert_before.addprevious(sep_p)

            # Clone and insert company line
            company_p = _clone_paragraph(company_template)
            _set_run_text(company_p, company_text)
            _normalize_spacing(company_p)
            insert_before.addprevious(company_p)

            # Clone and insert role line (with small space after, before first bullet)
            role_p = _clone_paragraph(role_template)
            _set_run_text(role_p, role_text)
            _normalize_spacing(role_p)
            spacing = role_p.find(f"{{{W_NS}}}pPr/{{{W_NS}}}spacing")
            if spacing is not None:
                spacing.set(f"{{{W_NS}}}after", "80")
            insert_before.addprevious(role_p)

            # Clone and insert each bullet — keep numPr for proper list formatting
            for bullet_text in bullets_data:
                cleaned = _clean_bullet(str(bullet_text)) if bullet_text else ""
                if not cleaned:
                    continue
                bullet_p = _clone_paragraph(bullet_template)
                _set_run_text_with_bold(bullet_p, cleaned)
                _normalize_spacing(bullet_p)
                insert_before.addprevious(bullet_p)

        if early_careers and isinstance(early_careers, dict):
            ec_heading = str(early_careers.get("heading") or "").strip()
            ec_lines = early_careers.get("lines") or []
            if ec_heading and ec_lines:
                sep_ec = _clone_paragraph(separator_template)
                _normalize_spacing(sep_ec)
                insert_before.addprevious(sep_ec)
                heading_p = _clone_paragraph(company_template)
                _set_run_text(heading_p, ec_heading)
                _normalize_spacing(heading_p)
                insert_before.addprevious(heading_p)
                for ln in ec_lines:
                    if not isinstance(ln, dict):
                        continue
                    title = str(ln.get("title") or "").strip()
                    co = str(ln.get("company") or "").strip()
                    raw = str(ln.get("text") or "").strip()
                    cleaned = _clean_bullet(raw) if raw else ""
                    if not cleaned:
                        continue
                    prefix = ", ".join(p for p in [title, co] if p)
                    full_line = f"{prefix}: {cleaned}" if prefix else cleaned
                    bullet_p = _clone_paragraph(bullet_template)
                    _set_run_text_with_bold(bullet_p, full_line)
                    _normalize_spacing(bullet_p)
                    insert_before.addprevious(bullet_p)

        # Add a blank separator before Core Competencies/Skills heading
        sep_before_skills = _clone_paragraph(separator_template)
        insert_before.addprevious(sep_before_skills)

    # --- 5. Skills section: keep (default), fill with AI data, or skip ---
    sm = (skills_mode or "keep").strip().lower()
    if sm not in ("keep", "fill", "skip"):
        sm = "keep"
    effective_skills = sm
    if sm == "fill" and not skills:
        effective_skills = "skip"

    doc_body = doc.element.body
    if effective_skills == "skip":
        # Remove Core Competencies heading paragraph
        comp_elem = None
        for p in doc_body.iterchildren(f"{{{W_NS}}}p"):
            t_texts = [t.text or "" for t in p.iter(f"{{{W_NS}}}t")]
            if "core competencies" in " ".join(t_texts).lower():
                comp_elem = p
                break
        if comp_elem is not None:
            doc_body.remove(comp_elem)
        # Remove skills table (Table 1)
        if len(doc.tables) > 1:
            tbl_elem = doc.tables[1]._tbl
            doc_body.remove(tbl_elem)
        # Remove blank paragraph before Education
        for p in list(doc_body.iterchildren(f"{{{W_NS}}}p")):
            t_texts = [t.text or "" for t in p.iter(f"{{{W_NS}}}t")]
            if "education" in " ".join(t_texts).strip().lower():
                prev = p.getprevious()
                if prev is not None and prev.tag == f"{{{W_NS}}}p":
                    prev_texts = [t.text or "" for t in prev.iter(f"{{{W_NS}}}t")]
                    if not "".join(prev_texts).strip():
                        doc_body.remove(prev)
                break

    elif effective_skills == "fill" and len(doc.tables) > 1:
        # Fill skills table with AI-generated data.
        # Use one TABLE ROW per skill category so left (category) and right (skills)
        # stay vertically aligned regardless of text wrapping.
        skills_table = doc.tables[1]
        orig_row = skills_table.rows[0]
        left_paras = orig_row.cells[0].paragraphs
        right_paras = orig_row.cells[1].paragraphs

        # Save paragraph templates before clearing
        cat_template = copy.deepcopy(left_paras[0]._element) if left_paras else None
        # For skills, use a plain paragraph (no numPr) to avoid bullet rendering
        # issues inside table cells after Google Docs conversion.
        skill_template = copy.deepcopy(left_paras[0]._element) if left_paras else None

        # Save the row element as template for cloning
        orig_tr = copy.deepcopy(orig_row._tr)

        # Clear existing first row content
        for cell in [orig_row.cells[0], orig_row.cells[1]]:
            for p in list(cell._element.iterchildren(f"{{{W_NS}}}p")):
                cell._element.remove(p)

        tbl_elem = skills_table._tbl
        for i, skill in enumerate(skills):
            if not isinstance(skill, dict):
                continue
            cat = skill.get("category", "")
            line = skill.get("skills_line", "")

            if i == 0:
                # Use the existing (now empty) first row
                left_tc = orig_row.cells[0]._element
                right_tc = orig_row.cells[1]._element
            else:
                # Clone a new row and append to table
                new_tr = copy.deepcopy(orig_tr)
                # Clear content from cloned row cells
                for tc in new_tr.findall(f"{{{W_NS}}}tc"):
                    for p in list(tc.iterchildren(f"{{{W_NS}}}p")):
                        tc.remove(p)
                tbl_elem.append(new_tr)
                tcs = new_tr.findall(f"{{{W_NS}}}tc")
                left_tc = tcs[0]
                right_tc = tcs[1] if len(tcs) > 1 else tcs[0]

            # Category paragraph (left cell) — bold
            if cat_template is not None:
                cat_p = _clone_paragraph(cat_template)
                _set_run_text(cat_p, cat)
                left_tc.append(cat_p)
            # Skill line paragraph (right cell) — plain text, no bullet
            if skill_template is not None:
                skill_p = _clone_paragraph(skill_template)
                _set_run_text(skill_p, line)
                _remove_bold(skill_p)
                right_tc.append(skill_p)

    elif sm == "keep" and len(doc.tables) > 1:
        # Restructure the skills table so each category gets its own row.
        # The template stores all categories in one left cell and all skill lines
        # in one right cell, which causes misalignment when Google Docs wraps text
        # at different heights.  Splitting into one row per category fixes this.
        skills_table = doc.tables[1]
        if skills_table.rows:
            first_row = skills_table.rows[0]
            left_cell = first_row.cells[0]
            right_cell = first_row.cells[1] if len(first_row.cells) > 1 else None

            if right_cell is not None:
                left_paras = [p for p in left_cell.paragraphs if p.text.strip()]
                right_paras = [p for p in right_cell.paragraphs if p.text.strip()]

                if len(left_paras) > 1 and len(right_paras) > 0:
                    # Save paragraph elements (deep copy)
                    left_elems = [copy.deepcopy(p._element) for p in left_paras]
                    right_elems = [copy.deepcopy(p._element) for p in right_paras]
                    # Save row XML as clone template
                    orig_tr = copy.deepcopy(first_row._tr)

                    # Remove extra rows if any exist
                    tbl_elem = skills_table._tbl
                    for row in skills_table.rows[1:]:
                        tbl_elem.remove(row._tr)

                    # Clear first row cells
                    for cell_elem in [left_cell._element, right_cell._element]:
                        for p in list(cell_elem.iterchildren(f"{{{W_NS}}}p")):
                            cell_elem.remove(p)

                    num_rows = max(len(left_elems), len(right_elems))
                    for i in range(num_rows):
                        if i == 0:
                            l_tc = left_cell._element
                            r_tc = right_cell._element
                        else:
                            new_tr = copy.deepcopy(orig_tr)
                            tcs = new_tr.findall(f"{{{W_NS}}}tc")
                            for tc in tcs:
                                for p in list(tc.iterchildren(f"{{{W_NS}}}p")):
                                    tc.remove(p)
                            tbl_elem.append(new_tr)
                            l_tc = tcs[0]
                            r_tc = tcs[1] if len(tcs) > 1 else tcs[0]

                        # Add category paragraph (left)
                        if i < len(left_elems):
                            l_tc.append(copy.deepcopy(left_elems[i]))
                        else:
                            etree.SubElement(l_tc, f"{{{W_NS}}}p")

                        # Add skill paragraph (right)
                        if i < len(right_elems):
                            r_tc.append(copy.deepcopy(right_elems[i]))
                        else:
                            etree.SubElement(r_tc, f"{{{W_NS}}}p")

    # --- 6. Education: left untouched ---

    # --- 7. Remove page breaks and trailing empty paragraphs to prevent blank last page ---
    doc_body = doc.element.body
    # Remove page breaks from runs (e.g. the education section has a trailing page break)
    for p in doc_body.iterchildren(f"{{{W_NS}}}p"):
        for run in p.findall(f"{{{W_NS}}}r"):
            for br in run.findall(f"{{{W_NS}}}br"):
                if br.get(f"{{{W_NS}}}type") == "page":
                    run.remove(br)
        # Also remove pageBreakBefore from paragraph properties
        ppr = p.find(f"{{{W_NS}}}pPr")
        if ppr is not None:
            pb = ppr.find(f"{{{W_NS}}}pageBreakBefore")
            if pb is not None and pb.get(f"{{{W_NS}}}val", "1") != "0":
                ppr.remove(pb)
    # Remove trailing empty paragraphs
    while True:
        last_p = None
        for child in reversed(list(doc_body)):
            tag = etree.QName(child.tag).localname
            if tag == "sectPr":
                continue
            if tag == "p":
                last_p = child
            break
        if last_p is None:
            break
        t_texts = [t.text or "" for t in last_p.iter(f"{{{W_NS}}}t")]
        if "".join(t_texts).strip():
            break
        doc_body.remove(last_p)

    return _save_doc(doc)


def _save_doc(doc: Document) -> bytes:
    """Save document to bytes."""
    buf = BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.read()
