#!/usr/bin/env python3
"""Fulfill xTalk Stripe checkouts — webhook event → token + email + sales log.

Usage:
  python scripts/social/stripe_fulfill_xtalk.py --status
  python scripts/social/stripe_fulfill_xtalk.py --event path/to/event.json
  python scripts/social/stripe_fulfill_xtalk.py --session cs_live_...
  python scripts/social/stripe_fulfill_xtalk.py --payload-file body.bin --sig "t=...,v1=..."
  python scripts/social/stripe_fulfill_xtalk.py --configure-links
      # requires XTALK_PUBLIC_BASE_URL — redirects both Payment Links to thanks page
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.xtalk_stripe import (  # noqa: E402
    BUY_URL,
    PAYMENT_LINK_ID,
    configure_payment_link_redirect,
    env,
    fulfill_checkout_session,
    handle_stripe_event,
    process_webhook_request,
    public_base_url,
    setup_path,
    static_download_url,
    stripe_request,
    stripe_secret,
    webhook_secret,
)

LAUNCH_LINK_ID = "plink_1TsMoqDHa6mDnQGTgKNpaINi"
STATE_PATH = ROOT / "data" / "social" / "xtalk_stripe_state.json"


def cmd_status() -> int:
    setup = setup_path()
    print(f"SETUP {setup} exists={setup.is_file()} size={setup.stat().st_size if setup.is_file() else 0}")
    print(f"BUY_URL {BUY_URL}")
    print(f"STRIPE_SECRET_KEY set={bool(stripe_secret())}")
    print(f"STRIPE_WEBHOOK_SECRET set={bool(webhook_secret())}")
    print(f"XTALK_PUBLIC_BASE_URL={public_base_url() or '(unset)'}")
    print(f"XTALK_STATIC_DOWNLOAD_URL={static_download_url() or '(unset)'}")
    print(f"RESEND_API_KEY set={bool(env('RESEND_API_KEY'))}")
    print(f"SMTP_HOST set={bool(env('SMTP_HOST'))}")
    return 0


def cmd_event(path: Path) -> int:
    event = json.loads(path.read_text(encoding="utf-8"))
    result = handle_stripe_event(event)
    if result is None:
        print(f"IGNORED type={event.get('type')}")
        return 0
    print(json.dumps(result, indent=2))
    return 0


def cmd_session(session_id: str) -> int:
    session = stripe_request("GET", f"/checkout/sessions/{session_id}")
    result = fulfill_checkout_session(session)
    print(json.dumps(result, indent=2))
    return 0


def cmd_payload(payload_file: Path, sig: str) -> int:
    raw = payload_file.read_bytes()
    status, body = process_webhook_request(raw, sig)
    print(json.dumps(body, indent=2))
    return 0 if status == 200 else 1


def cmd_configure_links(*, prefer_static: bool = True) -> int:
    if not stripe_secret():
        raise SystemExit("STRIPE_SECRET_KEY required")
    if prefer_static and not static_download_url():
        raise SystemExit("Set XTALK_STATIC_DOWNLOAD_URL (GitHub release asset) for durable redirects")
    if not prefer_static and not public_base_url():
        raise SystemExit("Set XTALK_PUBLIC_BASE_URL first (public https origin serving /ui/xtalk/thanks.html)")
    ids = [PAYMENT_LINK_ID, LAUNCH_LINK_ID]
    if STATE_PATH.is_file():
        state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        for key in ("payment_link_id", "payment_link_launch_id"):
            if state.get(key) and state[key] not in ids:
                ids.append(state[key])
    for plid in ids:
        updated = configure_payment_link_redirect(plid, prefer_static=prefer_static)
        ac = updated.get("after_completion") or {}
        redirect = (ac.get("redirect") or {}).get("url")
        print(f"UPDATED {plid} -> {redirect}")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="xTalk Stripe fulfillment")
    p.add_argument("--status", action="store_true")
    p.add_argument("--event", type=Path, help="Stripe event JSON")
    p.add_argument("--session", help="Checkout Session id (cs_...)")
    p.add_argument("--payload-file", type=Path)
    p.add_argument("--sig", default="")
    p.add_argument(
        "--configure-links",
        action="store_true",
        help="Point live Payment Links at durable GitHub download (default) or --thanks tunnel page",
    )
    p.add_argument(
        "--thanks",
        action="store_true",
        help="With --configure-links: use XTALK_PUBLIC_BASE_URL thanks page (needs live tunnel)",
    )
    args = p.parse_args()

    if args.status:
        return cmd_status()
    if args.configure_links:
        return cmd_configure_links(prefer_static=not args.thanks)
    if args.event:
        return cmd_event(args.event)
    if args.session:
        return cmd_session(args.session)
    if args.payload_file:
        return cmd_payload(args.payload_file, args.sig)
    p.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
