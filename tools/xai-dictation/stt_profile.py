"""xTalk STT pacing / keyterms — shipping defaults (no accent-mode UI).

Scottish-accent experiments stay in Skunk Foundry on the desktop, not this product.
"""

from __future__ import annotations

# Product names only — keep each ≤50 chars; API allows up to 100 terms.
PRODUCT_KEYTERMS: tuple[str, ...] = ("xtalk", "netwrx")

LIVE_COMMIT_MS_DEFAULT = 350
ENDPOINTING_MS_DEFAULT = 400
SMART_TURN_TIMEOUT_MS = 4000


def normalize_profile(_name: str | None = None) -> str:
    """Shipping build always uses the default profile (ignore leftover prefs)."""
    return "default"


def keyterms_for_profile(_profile: str | None = None) -> tuple[str, ...]:
    return PRODUCT_KEYTERMS


def live_commit_ms(_profile: str | None = None) -> int:
    return LIVE_COMMIT_MS_DEFAULT


def endpointing_ms(_profile: str | None = None) -> int:
    return ENDPOINTING_MS_DEFAULT


def smart_turn_threshold(_profile: str | None = None) -> float | None:
    return None


def profile_label(_profile: str | None = None) -> str:
    return "English"
