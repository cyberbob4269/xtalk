"""Tests for STT endpoint routing (BYOK vs hosted proxy)."""

from __future__ import annotations

from unittest.mock import patch

from src import stt_routing


def test_resolve_stt_post_byok() -> None:
    with patch.object(stt_routing, "resolve_user_xai_api_key", return_value="xai-test-key"):
        url, headers = stt_routing.resolve_stt_post()
    assert url == stt_routing.XAI_STT_URL
    assert headers == {"Authorization": "Bearer xai-test-key"}


def test_resolve_stt_post_hosted() -> None:
    with patch.object(stt_routing, "resolve_user_xai_api_key", return_value=""):
        with patch.object(stt_routing, "get_stt_proxy_base_url", return_value="https://stt.example.com"):
            url, headers = stt_routing.resolve_stt_post()
    assert url == "https://stt.example.com/v1/stt"
    assert headers == {}


def test_resolve_stt_post_no_key_no_proxy() -> None:
    with patch.object(stt_routing, "resolve_user_xai_api_key", return_value=""):
        with patch.object(stt_routing, "get_stt_proxy_base_url", return_value=""):
            try:
                stt_routing.resolve_stt_post()
                raise AssertionError("expected RuntimeError")
            except RuntimeError as exc:
                assert "proxy" in str(exc).lower()
