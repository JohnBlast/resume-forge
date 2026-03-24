"""Helpers for bullet tailoring (as-is bank text vs tailored output)."""

from __future__ import annotations


def bullet_tailoring_changed(original_text: str | None, rewritten_text: str | None) -> bool:
    """True when tailored text differs from bank source (after trim)."""
    return (original_text or "").strip() != (rewritten_text or "").strip()
