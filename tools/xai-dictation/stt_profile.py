"""xTalk STT accent / pacing profiles (Scottish-first defaults)."""

from __future__ import annotations

# Bias terms help xAI STT lock onto Scots / UK English vocabulary.
# Keep each ≤50 chars; API allows up to 100 terms.
SCOTTISH_KEYTERMS: tuple[str, ...] = (
    "aye",
    "wee",
    "ken",
    "dinnae",
    "cannae",
    "didnae",
    "wasnae",
    "isnae",
    "gonnae",
    "pure",
    "dead",
    "braw",
    "lass",
    "lassie",
    "laddie",
    "hen",
    "pal",
    "mate",
    "glasgow",
    "edinburgh",
    "aberdeen",
    "dundee",
    "inverness",
    "scottish",
    "scotland",
    "britain",
    "british",
    "xtalk",
    "netwrx",
)

DEFAULT_PROFILE = "scottish"

# Slower = fewer wrong interim commits (user OK with lag).
LIVE_COMMIT_MS_SCOTTISH = 600
LIVE_COMMIT_MS_DEFAULT = 350
ENDPOINTING_MS_SCOTTISH = 1200  # silence before utterance-final (0–5000)
ENDPOINTING_MS_DEFAULT = 400
SMART_TURN_SCOTTISH = 0.55  # wait through mid-sentence pauses
SMART_TURN_TIMEOUT_MS = 4000


def normalize_profile(name: str | None) -> str:
    n = (name or DEFAULT_PROFILE).strip().lower()
    if n in ("scottish", "scots", "scotland", "en-gb-scotland", "uk-scotland"):
        return "scottish"
    if n in ("default", "en", "us", "neutral"):
        return "default"
    return DEFAULT_PROFILE


def keyterms_for_profile(profile: str | None) -> tuple[str, ...]:
    if normalize_profile(profile) == "scottish":
        return SCOTTISH_KEYTERMS
    return ("xtalk", "netwrx")


def live_commit_ms(profile: str | None) -> int:
    if normalize_profile(profile) == "scottish":
        return LIVE_COMMIT_MS_SCOTTISH
    return LIVE_COMMIT_MS_DEFAULT


def endpointing_ms(profile: str | None) -> int:
    if normalize_profile(profile) == "scottish":
        return ENDPOINTING_MS_SCOTTISH
    return ENDPOINTING_MS_DEFAULT


def smart_turn_threshold(profile: str | None) -> float | None:
    if normalize_profile(profile) == "scottish":
        return SMART_TURN_SCOTTISH
    return None


def profile_label(profile: str | None) -> str:
    return "Scottish English" if normalize_profile(profile) == "scottish" else "Standard English"
