"""Bullet bank service — CRUD, Excel/CSV import with row-level validation."""

from __future__ import annotations

import csv
import io
import uuid
from typing import Any

import openpyxl
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.bullet_bank import BulletBankEntry
from app.schemas.bullet_bank import (
    BulletBankEntryCreate,
    BulletBankEntryUpdate,
    BulletBankImportResult,
    BulkUpdateRequest,
    BulkDeleteRequest,
)
from app.services.profile_service import PROFILE_ID

REQUIRED_COLUMNS = {"company", "job_title", "date_range", "bullet_text"}
BULLET_MAX_CHARS = 300


def _parse_date_range(value: str) -> tuple[str | None, str | None]:
    """Parse 'June 2025 – January 2026' or 'Oct 2022 - June 2025' into start, end."""
    if not value or not value.strip():
        return None, None
    s = value.strip()
    for sep in ["–", "-", "—", " to "]:
        if sep in s:
            parts = s.split(sep, 1)
            return parts[0].strip() or None, parts[1].strip() if len(parts) > 1 else None
    return s, None


def _date_range_has_start(date_range: str) -> bool:
    """True if date_range parses to at least a start date (required for import)."""
    start, _ = _parse_date_range(date_range or "")
    return bool(start and start.strip())


def _validate_row(row: dict[str, str], row_num: int) -> list[str]:
    """Validate a single row. Returns list of error messages."""
    errors = []
    for col in REQUIRED_COLUMNS:
        val = (row.get(col) or "").strip()
        if not val:
            errors.append(f"Row {row_num}: missing {col.replace('_', ' ').title()}")
            continue
        if col == "date_range" and not _date_range_has_start(val):
            errors.append(f"Row {row_num}: Date Range must include a start date (e.g. 'Jan 2020 – Present')")
    bullet = (row.get("bullet_text") or "").strip()
    if bullet and len(bullet) > BULLET_MAX_CHARS:
        errors.append(f"Row {row_num}: bullet exceeds {BULLET_MAX_CHARS} characters (warning, not rejected)")
    return errors


def _header_to_canonical(header: str) -> str:
    """Map header to canonical key."""
    h = (header or "").strip().lower().replace(" ", "_")
    mapping = {
        "company": "company",
        "job_title": "job_title",
        "job title": "job_title",
        "date_range": "date_range",
        "date range": "date_range",
        "bullet_text": "bullet_text",
        "bullet text": "bullet_text",
        "bullet": "bullet_text",
        "city": "city",
        "country": "country",
        "product": "product",
    }
    return mapping.get(h, h)


def _normalize_company(name: str) -> str:
    return (name or "").strip().casefold()


def _bullet_list_sort_key(
    b: BulletBankEntry, company_recency: dict[str, tuple[int, int]]
) -> tuple:
    """Companies by most recent employment at that company (latest first); then role date; then title."""
    from app.utils.date_utils import position_sort_key

    dr = f"{b.date_range_start or ''} – {b.date_range_end or ''}".strip(" –") or None
    y, m = position_sort_key(
        b.start_month, b.start_year, b.end_month, b.end_year, dr
    )
    pos_score = y * 100 + m
    norm = _normalize_company(b.company)
    cb_y, cb_m = company_recency.get(norm, (0, 0))
    company_score = cb_y * 100 + cb_m
    return (
        -company_score,
        norm,
        -pos_score,
        b.job_title.lower(),
        b.bullet_id,
    )


async def get_bullets(db: AsyncSession) -> list[BulletBankEntry]:
    """List bullets: companies ordered by latest role there, then roles latest-first within company."""
    from app.utils.date_utils import position_sort_key

    result = await db.execute(
        select(BulletBankEntry).where(BulletBankEntry.profile_id == PROFILE_ID)
    )
    bullets = list(result.scalars().all())
    company_recency: dict[str, tuple[int, int]] = {}
    for b in bullets:
        dr = f"{b.date_range_start or ''} – {b.date_range_end or ''}".strip(" –") or None
        y, m = position_sort_key(
            b.start_month, b.start_year, b.end_month, b.end_year, dr
        )
        norm = _normalize_company(b.company)
        key = (y, m)
        if norm not in company_recency or key > company_recency[norm]:
            company_recency[norm] = key
    bullets.sort(key=lambda b: _bullet_list_sort_key(b, company_recency))
    return bullets


async def get_bullet(db: AsyncSession, bullet_id: str) -> BulletBankEntry | None:
    """Get a single bullet by ID."""
    result = await db.execute(
        select(BulletBankEntry).where(
            BulletBankEntry.bullet_id == bullet_id,
            BulletBankEntry.profile_id == PROFILE_ID,
        )
    )
    return result.scalar_one_or_none()


def _format_month_year(month: int | None, year: int | None) -> str | None:
    """Format month/year to display string e.g. 'Jan 2020'. None if both missing."""
    if year is None:
        return None
    months = ("", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    m = months[month] if month and 1 <= month <= 12 else ""
    return f"{m} {year}".strip() if m else str(year)


async def create_bullet(db: AsyncSession, data: BulletBankEntryCreate) -> BulletBankEntry:
    """Add a bullet manually. Start date (year) is required."""
    start_str = data.date_range_start
    end_str = data.date_range_end
    if data.start_year is not None or data.start_month is not None:
        start_str = _format_month_year(data.start_month, data.start_year) or start_str
    if data.end_year is not None or data.end_month is not None:
        end_str = _format_month_year(data.end_month, data.end_year) or end_str
    if not start_str and data.start_year is None:
        raise ValueError("Start date is required. Provide start year or date_range_start.")
    if (
        not data.early_career
        and data.start_year is not None
        and (data.start_month is None or not isinstance(data.start_month, int) or not (1 <= data.start_month <= 12))
    ):
        raise ValueError(
            "Start month is required for roles not marked Early career, or enable Early career for year-only dates."
        )
    bullet = BulletBankEntry(
        bullet_id=data.bullet_id if data.bullet_id else f"b_{uuid.uuid4().hex[:8]}",
        profile_id=PROFILE_ID,
        company=data.company,
        job_title=data.job_title,
        date_range_start=start_str,
        date_range_end=end_str,
        start_month=data.start_month,
        start_year=data.start_year,
        end_month=data.end_month,
        end_year=data.end_year,
        bullet_text=data.bullet_text,
        early_career=data.early_career,
        city=getattr(data, "city", None),
        country=getattr(data, "country", None),
        product=getattr(data, "product", None),
        import_source=data.import_source,
    )
    db.add(bullet)
    await db.flush()
    await db.refresh(bullet)
    return bullet


async def update_bullet(db: AsyncSession, bullet_id: str, data: BulletBankEntryUpdate) -> BulletBankEntry | None:
    """Update a bullet."""
    bullet = await get_bullet(db, bullet_id)
    if not bullet:
        return None
    update_data = data.model_dump(exclude_unset=True)
    for k, v in update_data.items():
        setattr(bullet, k, v)
    await db.flush()
    await db.refresh(bullet)
    return bullet


async def delete_bullet(db: AsyncSession, bullet_id: str) -> bool:
    """Delete a bullet."""
    bullet = await get_bullet(db, bullet_id)
    if not bullet:
        return False
    await db.delete(bullet)
    await db.flush()
    return True


async def bulk_update_role(db: AsyncSession, data: BulkUpdateRequest) -> int:
    """Update role metadata (company, job_title, dates, city, country, product) for multiple bullets."""
    result = await db.execute(
        select(BulletBankEntry).where(
            BulletBankEntry.bullet_id.in_(data.bullet_ids),
            BulletBankEntry.profile_id == PROFILE_ID,
        )
    )
    bullets = list(result.scalars().all())
    update_data = data.model_dump(exclude={"bullet_ids"}, exclude_unset=True)
    if not update_data:
        return 0
    # Format date_range_start/end from structured dates when provided
    if "start_month" in update_data or "start_year" in update_data:
        sm = update_data.get("start_month")
        sy = update_data.get("start_year")
        update_data["date_range_start"] = _format_month_year(sm, sy) or update_data.get("date_range_start")
    if update_data.get("date_range_end") == "Present":
        pass  # Keep Present as-is
    elif "end_month" in update_data or "end_year" in update_data:
        em = update_data.get("end_month")
        ey = update_data.get("end_year")
        update_data["date_range_end"] = _format_month_year(em, ey) or update_data.get("date_range_end")
    for bullet in bullets:
        for k, v in update_data.items():
            setattr(bullet, k, v)
    await db.flush()
    return len(bullets)


async def bulk_delete(db: AsyncSession, data: BulkDeleteRequest) -> int:
    """Delete multiple bullets."""
    result = await db.execute(
        select(BulletBankEntry).where(
            BulletBankEntry.bullet_id.in_(data.bullet_ids),
            BulletBankEntry.profile_id == PROFILE_ID,
        )
    )
    bullets = list(result.scalars().all())
    for bullet in bullets:
        await db.delete(bullet)
    await db.flush()
    return len(bullets)


async def import_from_csv(
    db: AsyncSession, content: bytes | str, filename: str = ""
) -> BulletBankImportResult:
    """Import bullets from CSV. Row-level validation per PRD §4."""
    text = content.decode("utf-8-sig") if isinstance(content, bytes) else content
    reader = csv.DictReader(io.StringIO(text))
    headers = reader.fieldnames or []
    rows = list(reader)
    imported = 0
    errors: list[dict[str, Any]] = []
    for i, row in enumerate(rows):
        row_num = i + 2  # 1-indexed + header
        canonical = {_header_to_canonical(h): (v or "").strip() for h, v in row.items() if h}
        row_errors = _validate_row(canonical, row_num)
        if any("missing" in e for e in row_errors):
            errors.append({"row": row_num, "errors": row_errors})
            continue
        company = canonical.get("company", "").strip()
        job_title = canonical.get("job_title", "").strip()
        date_range = canonical.get("date_range", "").strip()
        bullet_text = canonical.get("bullet_text", "").strip()
        city = canonical.get("city", "").strip() or None
        country = canonical.get("country", "").strip() or None
        product = canonical.get("product", "").strip() or None
        start, end = _parse_date_range(date_range)
        try:
            bullet = BulletBankEntry(
                bullet_id=f"b_{uuid.uuid4().hex[:8]}",
                profile_id=PROFILE_ID,
                company=company,
                job_title=job_title,
                date_range_start=start,
                date_range_end=end,
                bullet_text=bullet_text,
                early_career=False,
                city=city,
                country=country,
                product=product,
                import_source="excel",
            )
            db.add(bullet)
            imported += 1
        except Exception as e:
            errors.append({"row": row_num, "errors": [str(e)]})
    return BulletBankImportResult(imported_count=imported, rejected_count=len(rows) - imported, errors=errors)


async def import_from_xlsx(db: AsyncSession, content: bytes) -> BulletBankImportResult:
    """Import bullets from XLSX. Row-level validation."""
    wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    ws = wb.active
    if not ws:
        return BulletBankImportResult(imported_count=0, rejected_count=0, errors=[{"row": 0, "errors": ["No worksheet"]}])
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return BulletBankImportResult(imported_count=0, rejected_count=0, errors=[])
    headers = [str(h).strip().lower().replace(" ", "_") if h else "" for h in rows[0]]
    norm = {"company": "company", "job_title": "job_title", "job title": "job_title",
            "date_range": "date_range", "date range": "date_range",
            "bullet_text": "bullet_text", "bullet text": "bullet_text", "bullet": "bullet_text",
            "city": "city", "country": "country", "product": "product"}
    col_idx = {norm.get(h, h): i for i, h in enumerate(headers)}
    imported = 0
    errors: list[dict[str, Any]] = []
    for i, row in enumerate(rows[1:], start=2):
        vals = [str(v).strip() if v is not None else "" for v in (row or [])]
        canonical = {k: vals[idx] if idx < len(vals) else "" for k, idx in col_idx.items()}
        row_errors = _validate_row(canonical, i)
        if any("missing" in e for e in row_errors):
            errors.append({"row": i, "errors": row_errors})
            continue
        company = canonical.get("company", "")
        job_title = canonical.get("job_title", "")
        date_range = canonical.get("date_range", "")
        bullet_text = canonical.get("bullet_text", "")
        city = canonical.get("city", "").strip() or None
        country = canonical.get("country", "").strip() or None
        product = canonical.get("product", "").strip() or None
        start, end = _parse_date_range(date_range)
        try:
            bullet = BulletBankEntry(
                bullet_id=f"b_{uuid.uuid4().hex[:8]}",
                profile_id=PROFILE_ID,
                company=company,
                job_title=job_title,
                date_range_start=start,
                date_range_end=end,
                bullet_text=bullet_text,
                early_career=False,
                city=city,
                country=country,
                product=product,
                import_source="excel",
            )
            db.add(bullet)
            imported += 1
        except Exception as e:
            errors.append({"row": i, "errors": [str(e)]})
    wb.close()
    return BulletBankImportResult(
        imported_count=imported,
        rejected_count=len(rows) - 1 - imported,
        errors=errors,
    )
