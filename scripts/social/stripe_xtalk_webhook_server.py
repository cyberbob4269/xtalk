#!/usr/bin/env python3
"""Standalone xTalk Stripe webhook + download server (no Deep Space).

Default: http://127.0.0.1:8787
  POST /api/stripe/webhook
  GET  /api/xtalk/download?token=…
  GET  /api/xtalk/thanks?session_id=cs_…
  GET  /ui/xtalk/thanks.html
  GET  /healthz

Use with Stripe CLI:
  stripe listen --forward-to localhost:8787/api/stripe/webhook

Or Cloudflare Tunnel → this port for live webhooks.
"""
from __future__ import annotations

import argparse
import json
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib import parse

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.xtalk_stripe import (  # noqa: E402
    download_url_for_token,
    find_token_for_session,
    fulfill_checkout_session,
    issue_download_token,
    mark_download,
    process_webhook_request,
    resolve_token,
    setup_path,
    static_download_url,
    stripe_request,
    stripe_secret,
)

THANKS_HTML = ROOT / "ui" / "xtalk" / "thanks.html"


class Handler(BaseHTTPRequestHandler):
    server_version = "xTalkStripeWebhook/1.0"

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _json(self, status: int, body: dict) -> None:
        raw = json.dumps(body, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:  # noqa: N802
        parsed = parse.urlparse(self.path)
        path = parsed.path
        if path == "/healthz":
            self._json(200, {"ok": True, "service": "xtalk-stripe-webhook"})
            return
        if path in ("/ui/xtalk/thanks.html", "/xtalk/thanks", "/xtalk/thanks/"):
            if path != "/ui/xtalk/thanks.html":
                q = f"?{parsed.query}" if parsed.query else ""
                self.send_response(HTTPStatus.FOUND)
                self.send_header("Location", f"/ui/xtalk/thanks.html{q}")
                self.end_headers()
                return
            data = THANKS_HTML.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if path == "/api/xtalk/download":
            self._download(parsed)
            return
        if path == "/api/xtalk/thanks":
            self._thanks(parsed)
            return
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:  # noqa: N802
        path = parse.urlparse(self.path).path
        if path != "/api/stripe/webhook":
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        length = int(self.headers.get("Content-Length", "0") or 0)
        raw = self.rfile.read(length) if length else b""
        sig = self.headers.get("Stripe-Signature", "")
        status, body = process_webhook_request(raw, sig)
        self._json(status, body)

    def _download(self, parsed: parse.ParseResult) -> None:
        from src.xtalk_stripe import (
            iter_file_chunks,
            mark_download,
            parse_byte_range,
            resolve_token,
            setup_path,
            static_download_url,
        )

        params = parse.parse_qs(parsed.query)
        token = str(params.get("token", [""])[0]).strip()
        static = static_download_url()
        if static:
            self.send_response(HTTPStatus.FOUND)
            self.send_header("Location", static)
            self.end_headers()
            return
        rec = resolve_token(token) if token else None
        if not rec:
            self._json(403, {"error": "invalid or expired token"})
            return
        path = setup_path()
        if not path.is_file():
            self._json(404, {"error": "installer missing on server"})
            return
        size = path.stat().st_size
        range_hdr = self.headers.get("Range")
        byte_range = parse_byte_range(range_hdr, size)
        # Only count a full (non-Range) start once; resumes don't burn quota
        if byte_range is None:
            mark_download(token)
        if byte_range is None:
            start, end = 0, size - 1
            status = HTTPStatus.OK
        else:
            start, end = byte_range
            status = HTTPStatus.PARTIAL_CONTENT
        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Disposition", 'attachment; filename="xTalk-Setup.exe"')
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if byte_range is not None:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            for chunk in iter_file_chunks(path, start, end):
                self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return

    def _thanks(self, parsed: parse.ParseResult) -> None:
        params = parse.parse_qs(parsed.query)
        session_id = str(params.get("session_id", [""])[0]).strip()
        if not session_id.startswith("cs_"):
            self._json(400, {"error": "session_id required"})
            return
        if not stripe_secret():
            self._json(503, {"error": "STRIPE_SECRET_KEY not configured"})
            return
        existing = find_token_for_session(session_id)
        if existing:
            from src.xtalk_license import license_key_for_session

            self._json(
                200,
                {
                    "download_url": download_url_for_token(existing["token"]),
                    "session_id": session_id,
                    "license_key": license_key_for_session(session_id),
                    "cached": True,
                },
            )
            return
        try:
            session = stripe_request("GET", f"/checkout/sessions/{session_id}")
        except RuntimeError as exc:
            self._json(502, {"error": str(exc)})
            return
        status = session.get("payment_status") or ""
        if status not in ("paid", "no_payment_required"):
            self._json(402, {"error": f"not paid ({status})"})
            return
        try:
            entry = fulfill_checkout_session(session)
            url = entry.get("download_url")
            license_key = entry.get("license_key")
        except Exception:
            email = (session.get("customer_details") or {}).get("email") or ""
            tok = issue_download_token(
                session_id=session_id,
                email=email,
                amount_total=session.get("amount_total"),
                currency=session.get("currency") or "gbp",
            )
            url = download_url_for_token(tok["token"])
            from src.xtalk_license import license_key_for_session

            license_key = license_key_for_session(session_id)
        self._json(
            200,
            {
                "download_url": url,
                "session_id": session_id,
                "license_key": license_key,
            },
        )


def main() -> int:
    p = argparse.ArgumentParser(description="xTalk Stripe webhook server")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8787)
    args = p.parse_args()
    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"xTalk Stripe webhook on http://{args.host}:{args.port}")
    print(f"  POST /api/stripe/webhook")
    print(f"  GET  /healthz")
    print(f"Setup exists: {setup_path().is_file()}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
