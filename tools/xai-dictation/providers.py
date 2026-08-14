"""STT provider registry — xAI live; ElevenLabs stub for dropdown."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

_TOOL = Path(__file__).resolve().parent
_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _TOOL):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


@dataclass(frozen=True)
class Provider:
    id: str
    label: str
    env_var: str
    console_url: str
    enabled: bool
    help_blurb: str


PROVIDERS: dict[str, Provider] = {
    "xai": Provider(
        id="xai",
        label="xAI (Speech-to-Text)",
        env_var="XAI_API_KEY",
        console_url="https://console.x.ai",
        enabled=True,
        help_blurb="Optional: create an API key at console.x.ai → API Keys for direct billing and live streaming.",
    ),
    "elevenlabs": Provider(
        id="elevenlabs",
        label="ElevenLabs (coming soon)",
        env_var="ELEVENLABS_API_KEY",
        console_url="https://elevenlabs.io/app/settings/api-keys",
        enabled=False,
        help_blurb="ElevenLabs STT wiring ships in a later update. Choose xAI for now.",
    ),
}


def list_providers() -> list[Provider]:
    return list(PROVIDERS.values())


def get_provider(provider_id: str) -> Provider:
    return PROVIDERS.get(provider_id, PROVIDERS["xai"])


def validate_xai_key(api_key: str) -> tuple[bool, str]:
    """Lightweight auth check — POST empty-ish WAV; 401 = bad key, 200 = ok even if empty text."""
    import io
    import math
    import struct
    import wave

    from src.xai_stt import XAI_STT_URL, _encode_multipart
    import urllib.error
    import urllib.request
    import uuid

    key = (api_key or "").strip()
    if not key.startswith("xai-") and len(key) < 20:
        return False, "That does not look like an xAI API key."

    # Minimal silent-ish WAV (0.3s)
    sr, n = 16000, 4800
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = b"".join(struct.pack("<h", int(800 * math.sin(2 * math.pi * 440 * i / sr))) for i in range(n))
        wf.writeframes(frames)
    audio = buf.getvalue()
    boundary = f"----xai-stt-{uuid.uuid4().hex}"
    body = _encode_multipart(
        [("format", "false"), ("language", "en")],
        ("file", audio, "probe.wav"),
        boundary,
    )
    req = urllib.request.Request(
        XAI_STT_URL,
        data=body,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            if 200 <= resp.status < 300:
                return True, "Key works with xAI Speech-to-Text."
            return False, f"Unexpected status {resp.status}"
    except urllib.error.HTTPError as exc:
        if exc.code == 401:
            return False, "Invalid or missing API key (401)."
        if exc.code == 429:
            return False, "Rate limited — try again in a moment."
        detail = exc.read().decode("utf-8", errors="replace")[:200]
        # Empty transcription still means auth worked
        if exc.code == 400 and "empty" in detail.lower():
            return True, "Key accepted by xAI."
        return False, f"xAI error {exc.code}: {detail}"
    except Exception as exc:
        return False, f"Could not reach xAI: {exc}"


def validate_key(provider_id: str, api_key: str) -> tuple[bool, str]:
    p = get_provider(provider_id)
    if not p.enabled:
        return False, f"{p.label} is not available yet."
    if provider_id == "xai":
        return validate_xai_key(api_key)
    return False, "Unknown provider."


VALIDATORS: dict[str, Callable[[str], tuple[bool, str]]] = {
    "xai": validate_xai_key,
}
