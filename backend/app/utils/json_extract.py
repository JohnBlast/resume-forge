"""Extract JSON objects from LLM output without greedy-regex failures."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

log = logging.getLogger("resumeforge.json_extract")


def _balanced_object_span(text: str, start: int) -> tuple[int, int] | None:
    """
    If text[start] == '{', return (start, end) slice indices inclusive of the
    closing '}' for the balanced JSON object, or None.
    Tracks string literals so braces inside strings are ignored.
    """
    if start >= len(text) or text[start] != "{":
        return None
    depth = 0
    in_string = False
    escape = False
    i = start
    while i < len(text):
        c = text[i]
        if escape:
            escape = False
            i += 1
            continue
        if in_string:
            if c == "\\":
                escape = True
            elif c == '"':
                in_string = False
            i += 1
            continue
        if c == '"':
            in_string = True
            i += 1
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return (start, i)
        i += 1
    return None


def parse_json_object_from_text(text: str) -> dict[str, Any] | None:
    """
    Parse the first valid JSON object from model output.

    Handles:
    - Preamble / trailing prose (finds first `{`…`}` pair by bracket depth)
    - Markdown ```json … ``` fences
    - Nested objects (greedy ``{.*}`` regex breaks on nested `}` in values)
    """
    if not text or not str(text).strip():
        return None
    t = str(text).strip()
    # Strip opening fence
    m_open = re.match(r"^\s*```(?:json)?\s*\n?", t)
    if m_open:
        t = t[m_open.end() :]
    t = re.sub(r"\s*```\s*$", "", t).strip()

    pos = 0
    while pos < len(t):
        start = t.find("{", pos)
        if start < 0:
            break
        span = _balanced_object_span(t, start)
        if span is None:
            pos = start + 1
            continue
        _, end_idx = span
        chunk = t[start : end_idx + 1]
        try:
            out = json.loads(chunk)
            if isinstance(out, dict):
                return out
        except json.JSONDecodeError as e:
            log.debug(
                "json_extract parse attempt failed | start_pos=%d | error=%s | chunk_preview=%s",
                start,
                e,
                (chunk[:300] + "…") if len(chunk) > 300 else chunk,
            )
        pos = start + 1
    return None
