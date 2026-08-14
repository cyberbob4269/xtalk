"""Unit tests for xTalk trial clock and license unlock."""

from __future__ import annotations

import time

import pytest

from src import xtalk_license as lic


def _mock_store() -> dict:
    return {"prefs": {}, "env": {}}


def _load_prefs(store: dict) -> dict:
    return dict(store["prefs"])


def _save_prefs(store: dict, prefs: dict) -> None:
    store["prefs"] = dict(prefs)


def _get_env(store: dict, name: str) -> str:
    return store["env"].get(name, "")


def _set_env(store: dict, name: str, value: str) -> None:
    store["env"][name] = value


def _bind(store: dict) -> dict:
    return {
        "load_prefs": lambda: _load_prefs(store),
        "save_prefs": lambda p: _save_prefs(store, p),
        "get_user_env": lambda n: _get_env(store, n),
        "set_user_env": lambda n, v: _set_env(store, n, v),
    }


def test_license_key_roundtrip():
    session = "cs_test_unit_license_1"
    key = lic.license_key_for_session(session)
    assert key.startswith("XTALK-")
    assert lic.verify_license_key(key)
    assert not lic.verify_license_key("XTALK-INVALID-0000000000000000")


def test_licensed_skips_trial():
    store = _mock_store()
    kw = _bind(store)
    session = "cs_test_skip_trial"
    key = lic.license_key_for_session(session)
    lic.save_license(key, **kw)
    assert lic.is_licensed(**kw)
    started = lic.ensure_trial_started(now=time.time(), **kw)
    assert started == 0
    assert lic.trial_days_remaining(**kw) is None
    assert lic.can_dictate(**kw)


def test_trial_starts_on_first_run():
    store = _mock_store()
    kw = _bind(store)
    fixed = 1_700_000_000.0
    started = lic.ensure_trial_started(now=fixed, **kw)
    assert started == int(fixed)
    assert store["prefs"]["trial_started_at"] == int(fixed)
    assert store["env"][lic.TRIAL_STARTED_ENV] == str(int(fixed))


def test_trial_still_valid_within_seven_days():
    store = _mock_store()
    kw = _bind(store)
    start = 1_700_000_000.0
    lic.ensure_trial_started(now=start, **kw)
    now = start + 3 * 86400  # day 3
    assert lic.trial_days_remaining(now=now, **kw) == 4
    assert lic.can_dictate(now=now, **kw)
    assert not lic.trial_expired(now=now, **kw)


def test_trial_expired_after_seven_days():
    store = _mock_store()
    kw = _bind(store)
    start = 1_700_000_000.0
    lic.ensure_trial_started(now=start, **kw)
    now = start + lic.TRIAL_SECONDS + 1
    assert lic.trial_days_remaining(now=now, **kw) == 0
    assert lic.trial_expired(now=now, **kw)
    assert not lic.can_dictate(now=now, **kw)


def test_reinstall_uses_earliest_trial_marker():
    store = _mock_store()
    kw = _bind(store)
    early = 1_600_000_000
    late = 1_700_000_000
    # Simulate HKCU surviving reinstall with early start; prefs has later (tamper attempt)
    store["env"][lic.TRIAL_STARTED_ENV] = str(early)
    store["prefs"][lic.PREFS_TRIAL_STARTED_FIELD] = late
    started = lic.ensure_trial_started(now=late, **kw)
    assert started == early
    assert store["prefs"][lic.PREFS_TRIAL_STARTED_FIELD] == early


def test_save_license_rejects_invalid():
    store = _mock_store()
    kw = _bind(store)
    assert not lic.save_license("XTALK-bad-0000000000000000", **kw)
    assert not lic.is_licensed(**kw)


def test_deps_resolves_config_without_import_error():
    """_deps({}) must import config from tools/xai-dictation, not tools.xai_dictation."""
    lic._CONFIG_ON_PATH = False
    load_prefs, save_prefs, get_user_env, set_user_env = lic._deps({})
    assert callable(load_prefs)
    assert callable(save_prefs)
    assert callable(get_user_env)
    assert callable(set_user_env)
    prefs = load_prefs()
    assert isinstance(prefs, dict)
