"""xTalk trial clock and license unlock — local persistence, no phone-home."""

from __future__ import annotations

import hashlib
import hmac
import math
import re
import sys
import time
from collections.abc import Callable
from pathlib import Path

_CONFIG_ON_PATH = False
# Symmetric license pepper (format verification — not an API secret).
LICENSE_PEPPER = "xT4lk-N3twrx-v1-unlock"
TRIAL_DAYS = 7
TRIAL_SECONDS = TRIAL_DAYS * 24 * 3600

LICENSE_ENV = "XTALK_LICENSE"
TRIAL_STARTED_ENV = "XTALK_TRIAL_STARTED"
PREFS_LICENSE_FIELD = "license"
PREFS_TRIAL_STARTED_FIELD = "trial_started_at"

BUY_URL = "https://buy.stripe.com/8x26oHg5U0Fn6pI8Pubo400"

_LICENSE_KEY_RE = re.compile(
    r"^XTALK-([A-Za-z0-9_]+)-([A-Fa-f0-9]{16})$",
    re.IGNORECASE,
)


def _session_id_from_key_part(sid_part: str) -> str:
    """Rebuild Stripe Checkout session id from the license body segment."""
    sid_part = sid_part.strip()
    if sid_part.lower().startswith("cs_"):
        return sid_part.lower()
    return f"cs_{sid_part.lower()}"


def license_key_for_session(session_id: str) -> str:
    """Derive a permanent unlock code for a paid Checkout session."""
    session_id = (session_id or "").strip()
    if not session_id.startswith("cs_"):
        raise ValueError("session_id must start with cs_")
    sig = hmac.new(
        LICENSE_PEPPER.encode("utf-8"),
        session_id.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:16].upper()
    body = session_id[3:].upper()  # strip cs_ for shorter paste-friendly key
    return f"XTALK-{body}-{sig}"


def normalize_license_key(key: str) -> str:
    return (key or "").strip().upper()


def verify_license_key(key: str) -> bool:
    """Return True when key matches the embedded HMAC for its session segment."""
    norm = normalize_license_key(key)
    m = _LICENSE_KEY_RE.match(norm)
    if not m:
        return False
    sid_part, sig = m.group(1), m.group(2).upper()
    session_id = _session_id_from_key_part(sid_part)
    expected = license_key_for_session(session_id)
    return norm == expected


def _read_license_from_prefs(load_prefs: Callable[[], dict]) -> str:
    prefs = load_prefs()
    return str(prefs.get(PREFS_LICENSE_FIELD) or "").strip()


def _read_license_from_env(get_user_env: Callable[[str], str]) -> str:
    return (get_user_env(LICENSE_ENV) or "").strip()


def _ensure_config_on_path() -> None:
    """Match dictation_bar.py: tools/xai-dictation on sys.path, then `from config import …`."""
    global _CONFIG_ON_PATH
    if _CONFIG_ON_PATH:
        return
    tool_dir = Path(__file__).resolve().parents[1] / "tools" / "xai-dictation"
    root_dir = tool_dir.parents[1]
    for p in (root_dir, tool_dir):
        s = str(p)
        if s not in sys.path:
            sys.path.insert(0, s)
    _CONFIG_ON_PATH = True


def _deps(
    kw: dict,
) -> tuple[
    Callable[[], dict],
    Callable[[dict], None],
    Callable[[str], str],
    Callable[[str, str], None],
]:
    load_prefs = kw.get("load_prefs")
    save_prefs = kw.get("save_prefs")
    get_user_env = kw.get("get_user_env")
    set_user_env = kw.get("set_user_env")

    if load_prefs is None or get_user_env is None:
        _ensure_config_on_path()
        from config import get_user_env as _get_env
        from config import load_prefs as _load_prefs

        load_prefs = _load_prefs
        get_user_env = _get_env

    if save_prefs is None or set_user_env is None:
        _ensure_config_on_path()
        from config import save_prefs as _save_prefs
        from config import set_user_env as _set_env

        save_prefs = _save_prefs
        set_user_env = _set_env

    return load_prefs, save_prefs, get_user_env, set_user_env


def get_stored_license(**kw: object) -> str:
    """Return saved license from HKCU or prefs (HKCU wins)."""
    load_prefs, _, get_user_env, _ = _deps(kw)
    env_val = _read_license_from_env(get_user_env)
    pref_val = _read_license_from_prefs(load_prefs)
    return env_val or pref_val


def is_licensed(**kw: object) -> bool:
    key = get_stored_license(**kw)
    return bool(key) and verify_license_key(key)


def save_license(key: str, **kw: object) -> bool:
    """Persist a verified license to HKCU + prefs. Returns False if key invalid."""
    norm = normalize_license_key(key)
    if not verify_license_key(norm):
        return False
    load_prefs, save_prefs, _, set_user_env = _deps(kw)
    prefs = load_prefs()
    prefs[PREFS_LICENSE_FIELD] = norm
    save_prefs(prefs)
    set_user_env(LICENSE_ENV, norm)
    return True


def ensure_trial_started(now: float | None = None, **kw: object) -> int:
    """
    Record first-run timestamp when not licensed.
    Uses the earliest timestamp across prefs + HKCU so reinstall cannot extend trial.
    """
    if is_licensed(**kw):
        return 0

    load_prefs, save_prefs, get_user_env, set_user_env = _deps(kw)

    now_ts = int(now or time.time())
    prefs = load_prefs()
    pref_ts = int(prefs.get(PREFS_TRIAL_STARTED_FIELD) or 0)
    hkcu_raw = (get_user_env(TRIAL_STARTED_ENV) or "").strip()
    try:
        hkcu_ts = int(hkcu_raw) if hkcu_raw else 0
    except ValueError:
        hkcu_ts = 0

    if pref_ts and hkcu_ts:
        started = min(pref_ts, hkcu_ts)
    elif pref_ts:
        started = pref_ts
    elif hkcu_ts:
        started = hkcu_ts
    else:
        started = now_ts

    if pref_ts != started:
        prefs[PREFS_TRIAL_STARTED_FIELD] = started
        save_prefs(prefs)
    if hkcu_ts != started:
        set_user_env(TRIAL_STARTED_ENV, str(started))

    return started


def trial_days_remaining(now: float | None = None, **kw: object) -> int | None:
    """Days left in trial, or None when licensed."""
    if is_licensed(**kw):
        return None
    started = ensure_trial_started(now, **kw)
    if not started:
        return TRIAL_DAYS
    now_f = now or time.time()
    elapsed = now_f - started
    if elapsed >= TRIAL_SECONDS:
        return 0
    remaining_days = (TRIAL_SECONDS - elapsed) / 86400.0
    return max(1, int(math.ceil(remaining_days)))


def trial_expired(now: float | None = None, **kw: object) -> bool:
    if is_licensed(**kw):
        return False
    started = ensure_trial_started(now, **kw)
    now_f = now or time.time()
    return (now_f - started) >= TRIAL_SECONDS


def can_dictate(now: float | None = None, **kw: object) -> bool:
    return is_licensed(**kw) or not trial_expired(now, **kw)
