"""x.ai Speech-to-Text for Windows dictation and other LSST Live tooling."""

from __future__ import annotations

import json
import mimetypes
import uuid
from pathlib import Path
import urllib.error
import urllib.request

from src.stt_routing import XAI_STT_URL, resolve_stt_post
from src.xai_tts import _load_dotenv_once

DEFAULT_LANGUAGE = "en"


def _encode_multipart(
    fields: list[tuple[str, str]],
    file_field: tuple[str, bytes, str],
    boundary: str,
) -> bytes:
    """Build multipart/form-data body; file field must be last."""
    boundary_bytes = boundary.encode("ascii")
    chunks: list[bytes] = []
    for name, value in fields:
        chunks.extend(
            [
                b"--" + boundary_bytes,
                f'Content-Disposition: form-data; name="{name}"'.encode(),
                b"",
                value.encode("utf-8"),
            ]
        )
    file_name, file_data, filename = file_field
    mime = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    chunks.extend(
        [
            b"--" + boundary_bytes,
            (
                f'Content-Disposition: form-data; name="{file_name}"; filename="{filename}"'
            ).encode(),
            f"Content-Type: {mime}".encode(),
            b"",
            file_data,
        ]
    )
    chunks.extend([b"--" + boundary_bytes + b"--", b""])
    return b"\r\n".join(chunks)


def _stt_http_error_message(code: int, detail: str, *, byok: bool) -> str:
    if code == 401:
        return (
            "Invalid or missing XAI API key"
            if byok
            else "Hosted speech service rejected the request (401)"
        )
    if code == 413:
        return "Audio file too large (max 500 MB)"
    if code == 429:
        return "Speech rate limited — retry shortly"
    return f"STT HTTP {code}: {detail[:400]}"


def transcribe_xai_stt(
    wav_path: str | Path,
    *,
    api_key: str | None = None,
    language: str = DEFAULT_LANGUAGE,
    formatted: bool = True,
    keyterms: list[str] | tuple[str, ...] | None = None,
) -> str:
    """Transcribe a WAV (or other supported) file via x.ai STT or the hosted proxy."""
    _load_dotenv_once()
    post_url, auth_headers = resolve_stt_post(api_key=api_key)
    byok = bool(auth_headers)

    path = Path(wav_path)
    if not path.is_file():
        raise FileNotFoundError(f"Audio file not found: {path}")
    audio = path.read_bytes()
    if not audio:
        raise ValueError("Audio file is empty")

    fields: list[tuple[str, str]] = [
        ("format", "true" if formatted else "false"),
        ("language", language or DEFAULT_LANGUAGE),
    ]
    for term in keyterms or ():
        t = (term or "").strip()
        if t:
            fields.append(("keyterm", t[:50]))

    boundary = f"----xai-stt-{uuid.uuid4().hex}"
    body = _encode_multipart(
        fields,
        ("file", audio, path.name),
        boundary,
    )
    headers = {
        **auth_headers,
        "Content-Type": f"multipart/form-data; boundary={boundary}",
    }
    req = urllib.request.Request(
        post_url,
        data=body,
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(_stt_http_error_message(exc.code, detail, byok=byok)) from exc

    text = payload.get("text") if isinstance(payload, dict) else None
    if not isinstance(text, str):
        raise RuntimeError(f"STT unexpected response: {payload!r}"[:300])
    text = text.strip()
    if not text:
        raise RuntimeError("No speech detected in audio")
    return text
