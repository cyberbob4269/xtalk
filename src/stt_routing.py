"""Resolve STT endpoint: direct xAI when BYOK key present, else hosted proxy."""

from __future__ import annotations

import os
import sys
from pathlib import Path

XAI_STT_URL = "https://api.x.ai/v1/stt"
DEFAULT_STT_PROXY_BASE = "https://xtalk-stt-proxy.scott-2e7.workers.dev"
PROXY_URL_ENV = "XTALK_STT_PROXY_URL"


def get_stt_proxy_base_url() -> str:
    """Hosted STT proxy origin (no trailing slash). Overridable for dev/staging."""
    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Environment") as key:
                val, _ = winreg.QueryValueEx(key, PROXY_URL_ENV)
                raw = str(val).strip()
                if raw:
                    return raw.rstrip("/")
        except OSError:
            pass
    raw = (os.environ.get(PROXY_URL_ENV) or DEFAULT_STT_PROXY_BASE).strip()
    return raw.rstrip("/")


def resolve_user_xai_api_key(*, api_key: str | None = None) -> str:
    """Buyer BYOK key from explicit arg, Windows User env, or dev .env."""
    key = (api_key or "").strip()
    if key:
        return key
    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Environment") as key_handle:
                val, _ = winreg.QueryValueEx(key_handle, "XAI_API_KEY")
                key = str(val).strip()
        except OSError:
            key = ""
    if not key:
        key = (os.environ.get("XAI_API_KEY") or "").strip()
    # Stale OAuth tokens in User env are often 800+ chars; real xAI keys are short.
    if len(key) > 256:
        return ""
    if key or getattr(sys, "frozen", False):
        return key
    try:
        from src.xai_tts import _load_dotenv_once, _resolve_xai_api_key

        _load_dotenv_once()
        return (_resolve_xai_api_key() or "").strip()
    except Exception:
        return ""


def uses_byok_stt(*, api_key: str | None = None) -> bool:
    return bool(resolve_user_xai_api_key(api_key=api_key))


def resolve_stt_post(*, api_key: str | None = None) -> tuple[str, dict[str, str]]:
    """
    Return (post_url, auth_headers) for file STT.

    BYOK → direct api.x.ai with Bearer token.
    No key → hosted proxy (proxy injects Authorization server-side).
    """
    key = resolve_user_xai_api_key(api_key=api_key)
    if key:
        return XAI_STT_URL, {"Authorization": f"Bearer {key}"}
    base = get_stt_proxy_base_url()
    if not base:
        raise RuntimeError("No xAI API key and hosted speech proxy is not configured")
    return f"{base}/v1/stt", {}
