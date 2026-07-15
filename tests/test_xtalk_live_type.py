"""Tests for xTalk live typing + Scottish STT profile helpers."""

from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

TOOL = Path(__file__).resolve().parents[1] / "tools" / "xai-dictation"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOL))
sys.path.insert(0, str(ROOT))

from live_type import plan_live_append, stable_commit_text  # noqa: E402
from stt_profile import (  # noqa: E402
    endpointing_ms,
    keyterms_for_profile,
    live_commit_ms,
    normalize_profile,
    smart_turn_threshold,
)
from src.xai_stt_stream import build_stt_ws_url  # noqa: E402


def test_debounce_tiny_first_fragment() -> None:
    d, u, a = plan_live_append(prev_utterance="", typed_session="", core="Im", utterance_finalized=False)
    assert a == "noop" and d == "" and u == ""
    d, u, a = plan_live_append(
        prev_utterance="",
        typed_session="",
        core="Okay I am trying to text the speech box",
        utterance_finalized=False,
    )
    assert a == "first" and d.startswith("Okay")


def test_first_and_extend() -> None:
    d, u, a = plan_live_append(prev_utterance="", typed_session="", core="hello you", utterance_finalized=False)
    assert (d, u, a) == ("hello you", "hello you", "first")
    d, u, a = plan_live_append(
        prev_utterance="hello you",
        typed_session="hello you",
        core="hello you world",
        utterance_finalized=False,
    )
    assert (d, u, a) == (" world", "hello you world", "extend")


def test_ignore_shrink() -> None:
    d, u, a = plan_live_append(
        prev_utterance="hello world",
        typed_session="hello world",
        core="hello",
        utterance_finalized=False,
    )
    assert a == "ignore_shrink" and d == "" and u == "hello world"


def test_ignore_interim_revise_prevents_repeat() -> None:
    d, u, a = plan_live_append(
        prev_utterance="I think that",
        typed_session="I think that",
        core="I think the text is appearing",
        utterance_finalized=False,
    )
    assert a == "ignore_revise" and d == "" and u == "I think that"


def test_new_utt_only_after_finalized() -> None:
    d, u, a = plan_live_append(
        prev_utterance="hello world",
        typed_session="hello world",
        core="goodbye",
        utterance_finalized=False,
    )
    assert a == "ignore_revise" and d == ""
    d, u, a = plan_live_append(
        prev_utterance="hello world",
        typed_session="hello world",
        core="goodbye friend",
        utterance_finalized=True,
    )
    assert a == "new_utt" and d == " goodbye friend" and u == "goodbye friend"


def test_near_revision_after_final_does_not_retype() -> None:
    d, u, a = plan_live_append(
        prev_utterance="Next is going into the bowl",
        typed_session="Next is going into the bowl",
        core="Next is going into the box",
        utterance_finalized=True,
    )
    assert a == "ignore_revise" and d == "" and u == "Next is going into the bowl"


def test_cumulative_restatement_ignored() -> None:
    typed = "Okay Ive opened the bar up and Im talking into it now To see what happens"
    d, u, a = plan_live_append(
        prev_utterance="To see what happens",
        typed_session=typed,
        core="Okay Ive opened the bar up and Im talking into it now to see what happens",
        utterance_finalized=True,
    )
    assert a == "ignore_revise" and d == ""


def test_stable_commit_waits_for_complete_word() -> None:
    assert stable_commit_text("Okay I am try", locked=False) == "Okay I am"
    assert stable_commit_text("Okay I am trying", locked=False) == "Okay I am"
    assert stable_commit_text("Okay I am trying", locked=True) == "Okay I am trying"
    assert stable_commit_text("Hi", locked=False) == ""


def test_scottish_profile_slower_than_default() -> None:
    assert normalize_profile("scottish") == "scottish"
    assert live_commit_ms("scottish") > live_commit_ms("default")
    assert endpointing_ms("scottish") > endpointing_ms("default")
    assert smart_turn_threshold("scottish") is not None
    assert "aye" in keyterms_for_profile("scottish")


def test_build_stt_ws_url_includes_scottish_tuning() -> None:
    url = build_stt_ws_url(
        endpointing_ms=1200,
        keyterms=("aye", "wee"),
        smart_turn=0.55,
        smart_turn_timeout_ms=4000,
        language="en",
    )
    q = parse_qs(urlparse(url).query)
    assert q["endpointing"] == ["1200"]
    assert q["language"] == ["en"]
    assert q["smart_turn"] == ["0.55"]
    assert q["smart_turn_timeout"] == ["4000"]
    assert q["keyterm"] == ["aye", "wee"]
    assert q["interim_results"] == ["true"]
