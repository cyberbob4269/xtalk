"""Integration tests for x.ai STT client."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src import xai_stt


def test_transcribe_uses_hosted_proxy_without_key(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    wav = tmp_path / "a.wav"
    wav.write_bytes(b"RIFF" + b"\x00" * 40)
    monkeypatch.setattr(xai_stt, "_load_dotenv_once", lambda: None)

    mock_resp = MagicMock()
    mock_resp.read.return_value = json.dumps({"text": "Hello from proxy."}).encode()
    mock_resp.__enter__ = lambda s: s
    mock_resp.__exit__ = MagicMock(return_value=False)

    with patch("src.xai_stt.resolve_stt_post", return_value=("https://stt.example.com/v1/stt", {})):
        with patch("urllib.request.urlopen", return_value=mock_resp) as urlopen:
            text = xai_stt.transcribe_xai_stt(wav)

    assert text == "Hello from proxy."
    req = urlopen.call_args[0][0]
    assert req.full_url == "https://stt.example.com/v1/stt"
    assert "Authorization" not in req.headers


def test_transcribe_empty_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    wav = tmp_path / "empty.wav"
    wav.write_bytes(b"")
    monkeypatch.setattr(
        xai_stt,
        "resolve_stt_post",
        lambda **_: (xai_stt.XAI_STT_URL, {"Authorization": "Bearer xai-test"}),
    )
    with pytest.raises(ValueError, match="empty"):
        xai_stt.transcribe_xai_stt(wav)


def test_transcribe_success(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    wav = tmp_path / "speech.wav"
    wav.write_bytes(b"RIFF" + b"\x00" * 100)
    monkeypatch.setattr(
        xai_stt,
        "resolve_stt_post",
        lambda **_: (xai_stt.XAI_STT_URL, {"Authorization": "Bearer xai-test-key"}),
    )

    mock_resp = MagicMock()
    mock_resp.read.return_value = json.dumps({"text": "Hello world."}).encode()
    mock_resp.__enter__ = lambda s: s
    mock_resp.__exit__ = MagicMock(return_value=False)

    with patch("urllib.request.urlopen", return_value=mock_resp) as urlopen:
        text = xai_stt.transcribe_xai_stt(wav, language="en", formatted=True)

    assert text == "Hello world."
    req = urlopen.call_args[0][0]
    assert req.full_url == xai_stt.XAI_STT_URL
    assert req.get_method() == "POST"
    assert req.headers["Authorization"] == "Bearer xai-test-key"
    body = req.data.decode("latin-1")
    assert 'name="format"' in body
    assert 'name="language"' in body
    assert 'name="file"' in body
    assert body.rstrip().endswith("--")


def test_transcribe_http_401(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import urllib.error

    wav = tmp_path / "speech.wav"
    wav.write_bytes(b"data")
    monkeypatch.setattr(
        xai_stt,
        "resolve_stt_post",
        lambda **_: (xai_stt.XAI_STT_URL, {"Authorization": "Bearer bad"}),
    )

    err = urllib.error.HTTPError(
        xai_stt.XAI_STT_URL, 401, "Unauthorized", hdrs=None, fp=MagicMock(read=lambda: b"{}")
    )
    with patch("urllib.request.urlopen", side_effect=err):
        with pytest.raises(RuntimeError, match="Invalid or missing"):
            xai_stt.transcribe_xai_stt(wav)


def test_multipart_file_is_last() -> None:
    body = xai_stt._encode_multipart(
        [("format", "true"), ("language", "en")],
        ("file", b"audio-bytes", "rec.wav"),
        "boundary123",
    )
    text = body.decode("latin-1")
    file_pos = text.find('name="file"')
    lang_pos = text.find('name="language"')
    assert file_pos > lang_pos
