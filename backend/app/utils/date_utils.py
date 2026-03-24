"""Utilities for parsing date range strings for chronological sorting."""

from __future__ import annotations

import re
from datetime import datetime


def position_sort_key(
    start_month: int | None,
    start_year: int | None,
    end_month: int | None,
    end_year: int | None,
    date_range: str | None = None,
) -> tuple[int, int]:
    """
    Return sort key (year, month) for a position. Higher = more recent.
    Prefer structured month/year when available; else parse date_range string.
    Use for ordering roles latest-to-oldest.
    """
    if end_year is not None or end_month is not None:
        y = end_year or 0
        m = end_month if end_month and 1 <= end_month <= 12 else 12
        return (y, m)
    if end_year is None and end_month is None and (start_year is not None or start_month is not None):
        y = start_year or 0
        m = start_month if start_month and 1 <= start_month <= 12 else 12
        return (y, m)
    return date_range_sort_key(date_range)


def date_range_sort_key(date_range: str | None) -> tuple[int, int]:
    """
    Return a sort key (year, month) for date_range, with higher values = more recent.
    Use for sorting roles latest-to-oldest: sort(key=..., reverse=True).

    Examples:
        "2020 – 2024" -> (2024, 12)
        "Jan 2022 – Present" -> (9999, 12)
        "2022" -> (2022, 12)
    """
    if not date_range or not str(date_range).strip():
        return (0, 0)
    t = str(date_range).strip()
    # Prefer end date (after separator); use start if no separator
    for sep in ["–", "-", "—", " to "]:
        if sep in t:
            parts = t.split(sep, 2)
            end_part = (parts[1].strip() if len(parts) > 1 else "").strip()
            if end_part:
                t = end_part
            break
    t_lower = t.lower()
    if "present" in t_lower or "current" in t_lower or "now" in t_lower:
        return (9999, 12)
    year = _extract_year(t)
    month = _extract_month(t)
    return (year or 0, month or 12)


def _extract_year(s: str) -> int | None:
    """Extract 4-digit year from string."""
    m = re.search(r"\b(19|20)\d{2}\b", s)
    return int(m.group(0)) if m else None


def years_from_date_range_string(date_range: str | None) -> list[int]:
    """Collect all plausible years from a date range; include current year when end is Present/current."""
    if not date_range or not str(date_range).strip():
        return []
    t = str(date_range).strip()
    years = [int(m.group(0)) for m in re.finditer(r"\b(19|20)\d{2}\b", t)]
    if re.search(r"\b(present|current|now)\b", t, re.IGNORECASE):
        years.append(datetime.now().year)
    return years


def early_careers_year_label(date_ranges: list[str | None]) -> str | None:
    """Min–max year label for an Early Careers heading, e.g. ``2015–2019``."""
    all_years: list[int] = []
    for dr in date_ranges:
        all_years.extend(years_from_date_range_string(dr))
    if not all_years:
        return None
    lo, hi = min(all_years), max(all_years)
    return f"{lo}–{hi}" if lo != hi else str(lo)


def _extract_month(s: str) -> int | None:
    """Extract month (1-12) from string if present."""
    months = {
        "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
        "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
    }
    s_lower = s.lower()
    for abbr, num in months.items():
        if abbr in s_lower:
            return num
    return None


def order_selected_bullets_chronologically(bullets: list, *, key_company: str = "role_company", key_title: str = "role_title", key_date: str = "date_range", key_sort: str = "sort_order") -> list:
    """
    Group bullets by (company, title), sort roles by date (latest first), return flattened list.
    Works with both ORM objects and dict-like objects (attribute access).
    """
    from collections import defaultdict

    ordered = sorted(bullets, key=lambda x: (getattr(x, key_company), getattr(x, key_title), getattr(x, key_sort) or 0))
    grouped = defaultdict(list)
    for b in ordered:
        grouped[(getattr(b, key_company), getattr(b, key_title))].append(b)

    def role_sort_key(item):
        (company, title), group_bullets = item
        y, m = date_range_sort_key(getattr(group_bullets[0], key_date))
        return (y, m, company, title)

    result = []
    for (company, title), group_bullets in sorted(grouped.items(), key=role_sort_key, reverse=True):
        result.extend(group_bullets)
    return result
