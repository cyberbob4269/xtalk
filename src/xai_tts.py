"""xAI credential helpers — User env, process env, and dev-only .env fallback."""

from __future__ import annotations

import os
import sys
from pathlib import Path

_DOTENV_LOADED = False


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _load_dotenv_once() -> None:
    """Load project .env into os.environ (dev only; skipped when frozen)."""
    global _DOTENV_LOADED
    if _DOTENV_LOADED or getattr(sys, "frozen", False):
        _DOTENV_LOADED = True
        return
    _DOTENV_LOADED = True
    env_path = _repo_root() / ".env"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def _resolve_xai_api_key() -> str:
    """Return a user-supplied xAI API key, if any (never a hosted-proxy secret)."""
    _load_dotenv_once()
    key = (os.environ.get("XAI_API_KEY") or "").strip()
    if key and len(key) <= 256:
        return key
    return ""
