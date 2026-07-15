"""Tests for xTalk dictation text normalization (no punctuation)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[1] / "tools" / "xai-dictation"
sys.path.insert(0, str(TOOL))

from text_format import normalize_dictation_text, preview_dictation_text, strip_punctuation  # noqa: E402


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Hello, world!", "Hello world"),
        ("  one… two?  ", "one two"),
        ("Don't stop.", "Dont stop"),
        ("$100.50 please!", "100 50 please"),
        ("", ""),
        ("!!!", ""),
    ],
)
def test_strip_punctuation(raw: str, expected: str) -> None:
    assert strip_punctuation(raw) == expected


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Hello, world!", "Hello world"),
        ("ok", "ok"),
        ("", ""),
        ("   ", ""),
        ("Wait—what?", "Wait what"),
    ],
)
def test_normalize_no_pad(raw: str, expected: str) -> None:
    assert normalize_dictation_text(raw) == expected


def test_preview_truncates() -> None:
    long = "word " * 30
    out = preview_dictation_text(long, max_chars=20)
    assert len(out) <= 20
    assert out.endswith("…")
