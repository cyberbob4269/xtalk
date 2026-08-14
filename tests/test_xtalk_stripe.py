#!/usr/bin/env python3
"""Unit tests for xTalk Stripe webhook signature + fulfill."""
from __future__ import annotations

import hashlib
import hmac
import json
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
import sys

sys.path.insert(0, str(ROOT))

from src import xtalk_stripe as xs


def _sign(payload: bytes, secret: str, ts: int | None = None) -> str:
    ts = int(time.time()) if ts is None else ts
    signed = f"{ts}.".encode("utf-8") + payload
    sig = hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()
    return f"t={ts},v1={sig}"


def test_verify_stripe_signature_ok():
    payload = b'{"type":"checkout.session.completed"}'
    secret = "whsec_test_secret"
    assert xs.verify_stripe_signature(payload, _sign(payload, secret), secret)


def test_verify_stripe_signature_bad():
    payload = b'{"type":"checkout.session.completed"}'
    secret = "whsec_test_secret"
    assert not xs.verify_stripe_signature(payload, _sign(payload, "other"), secret)


def test_process_webhook_requires_secret(monkeypatch):
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "")
    # Force reload of env cache behavior — clear and set empty
    monkeypatch.setattr(xs, "webhook_secret", lambda: "")
    status, body = xs.process_webhook_request(b"{}", "")
    assert status == 503
    assert "STRIPE_WEBHOOK_SECRET" in body["error"]


def test_process_webhook_fulfills(monkeypatch, tmp_path):
    secret = "whsec_unit"
    monkeypatch.setattr(xs, "webhook_secret", lambda: secret)
    monkeypatch.setattr(xs, "SALES_LOG", tmp_path / "sales.jsonl")
    monkeypatch.setattr(xs, "LEARNING_LOG", tmp_path / "learn.jsonl")
    monkeypatch.setattr(xs, "FULFILL_QUEUE", tmp_path / "queue.md")
    monkeypatch.setattr(xs, "TOKENS_PATH", tmp_path / "tokens.json")
    monkeypatch.setattr(xs, "PULSE_QUEUE", tmp_path / "pulse.md")
    monkeypatch.setattr(xs, "send_fulfillment_email", lambda **kw: False)
    monkeypatch.setattr(xs, "public_base_url", lambda: "https://example.test")
    monkeypatch.setattr(xs, "static_download_url", lambda: "")
    monkeypatch.setattr(xs, "setup_path", lambda: tmp_path / "missing.exe")

    session = {
        "id": "cs_test_unit_webhook_1",
        "payment_status": "paid",
        "amount_total": 1499,
        "currency": "gbp",
        "customer_details": {"email": "buyer@example.com"},
    }
    event = {
        "type": "checkout.session.completed",
        "data": {"object": session},
    }
    payload = json.dumps(event).encode("utf-8")
    status, body = xs.process_webhook_request(payload, _sign(payload, secret))
    assert status == 200
    assert body["fulfilled"] is True
    assert body["result"]["email"] == "buyer@example.com"
    assert body["result"]["license_key"].startswith("XTALK-")
    assert "https://example.test/api/xtalk/download?token=" in body["result"]["download_url"]
    # idempotent
    status2, body2 = xs.process_webhook_request(payload, _sign(payload, secret))
    assert status2 == 200
    assert body2["result"]["cached"] is True


def test_parse_byte_range():
    assert xs.parse_byte_range(None, 100) is None
    assert xs.parse_byte_range("bytes=0-9", 100) == (0, 9)
    assert xs.parse_byte_range("bytes=50-", 100) == (50, 99)
    assert xs.parse_byte_range("bytes=-10", 100) == (90, 99)


def test_ignore_unpaid_session(monkeypatch, tmp_path):
    secret = "whsec_unit"
    monkeypatch.setattr(xs, "webhook_secret", lambda: secret)
    event = {
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "id": "cs_unpaid",
                "payment_status": "unpaid",
            }
        },
    }
    payload = json.dumps(event).encode("utf-8")
    status, body = xs.process_webhook_request(payload, _sign(payload, secret))
    assert status == 200
    assert body["fulfilled"] is False
