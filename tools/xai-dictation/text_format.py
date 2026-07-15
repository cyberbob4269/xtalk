"""Normalize dictation text for paste / live preview (no punctuation)."""

from __future__ import annotations

import re

# Keep letters/digits/whitespace; drop punctuation and symbols (incl. underscores).
_NON_WORD = re.compile(r"[^\w\s]+", re.UNICODE)
_UNDERSCORE = re.compile(r"_+")
_MULTI_SPACE = re.compile(r"\s+")


def strip_punctuation(raw: str) -> str:
    """Remove punctuation/symbols; collapse whitespace. No leading/trailing spaces."""
    if not raw:
        return ""
    # Drop apostrophes without inserting a gap ("don't" → "dont").
    text = raw.replace("'", "").replace("’", "").replace("`", "")
    text = _NON_WORD.sub(" ", text)
    text = _UNDERSCORE.sub(" ", text)
    return _MULTI_SPACE.sub(" ", text).strip()


def normalize_dictation_text(raw: str) -> str:
    """
    Paste-ready dictation: no punctuation, collapsed internal spaces.
    No leading/trailing pad spaces.
    Empty input → "".
    """
    return strip_punctuation(raw)


def preview_dictation_text(raw: str, *, max_chars: int = 48) -> str:
    """Bar/status preview — stripped, no pad, truncated with ellipsis."""
    core = strip_punctuation(raw)
    if not core:
        return ""
    if len(core) <= max_chars:
        return core
    return core[: max_chars - 1].rstrip() + "…"
