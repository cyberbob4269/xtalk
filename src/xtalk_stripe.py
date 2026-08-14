"""xTalk Stripe fulfillment helpers — sales log, download tokens, optional email."""
from __future__ import annotations

import hashlib
import hmac
import json
from src.xtalk_license import license_key_for_session
import os
import secrets
import smtplib
import time
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Any
from urllib import error, parse, request

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SOCIAL = DATA / "social"
SALES_LOG = SOCIAL / "xtalk_sales.jsonl"
LEARNING_LOG = SOCIAL / "creator_learning_log.jsonl"
FULFILL_QUEUE = SOCIAL / "xtalk_fulfillment_queue.md"
TOKENS_PATH = DATA / "xtalk_download_tokens.json"
SETUP_EXE = ROOT / "dist" / "xai-dictation" / "xTalk-Setup.exe"
BLURB_MD = ROOT / "docs" / "xai-dictation" / "listing" / "STRIPE_BLURB.md"
PULSE_QUEUE = SOCIAL / "campaigns" / "PULSE-DESK-DAILY-QUEUE.md"

PRODUCT_ID = "prod_Us6KBSKGSEFRWZ"
PRICE_ID_FULL = "price_1TsM8HDHa6mDnQGTwBpLBaH3"
PAYMENT_LINK_ID = "plink_1TsMEIDHa6mDnQGTfnIGps3i"
BUY_URL = "https://buy.stripe.com/8x26oHg5U0Fn6pI8Pubo400"

TOKEN_TTL_SECONDS = 7 * 24 * 3600  # 7 days


def _load_dotenv() -> None:
    env_path = ROOT / ".env"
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


def env(name: str, default: str = "") -> str:
    _load_dotenv()
    return (os.environ.get(name) or default).strip()


def stripe_secret() -> str:
    return (
        env("STRIPE_SECRET_KEY")
        or env("STRIPE_API_KEY")
        or env("STRIPE_API_SECRET")
        or env("stripe_API_secret")
    )


def webhook_secret() -> str:
    return env("STRIPE_WEBHOOK_SECRET")


def fulfill_secret() -> str:
    return env("XTALK_FULFILL_SECRET") or stripe_secret() or "xtalk-dev-only-change-me"


def public_base_url() -> str:
    return env("XTALK_PUBLIC_BASE_URL").rstrip("/")


def static_download_url() -> str:
    """Optional permanent hosted Setup URL (R2/S3/GitHub Release)."""
    return env("XTALK_STATIC_DOWNLOAD_URL")


def setup_path() -> Path:
    override = env("XTALK_SETUP_PATH")
    return Path(override) if override else SETUP_EXE


def extract_blurb() -> str:
    text = BLURB_MD.read_text(encoding="utf-8")
    if "```" in text:
        parts = text.split("```")
        if len(parts) >= 2:
            return parts[1].strip()
    return text.strip()[:500]


def stripe_request(
    method: str,
    path: str,
    *,
    data: dict[str, Any] | None = None,
    form: bool = True,
) -> dict[str, Any]:
    key = stripe_secret()
    if not key:
        raise RuntimeError("STRIPE_SECRET_KEY not set in .env")
    url = f"https://api.stripe.com/v1{path}"
    body: bytes | None = None
    headers = {"Authorization": f"Bearer {key}"}
    if data is not None:
        if form:
            body = parse.urlencode(_flatten(data), doseq=True).encode("utf-8")
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            body = json.dumps(data).encode("utf-8")
            headers["Content-Type"] = "application/json"
    req = request.Request(url, data=body, headers=headers, method=method.upper())
    try:
        with request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:800]
        raise RuntimeError(f"Stripe {method} {path} → {exc.code}: {detail}") from exc


def _flatten(data: dict[str, Any], prefix: str = "") -> list[tuple[str, str]]:
    """Flatten nested dicts/lists into Stripe form encoding."""
    items: list[tuple[str, str]] = []
    for key, value in data.items():
        full = f"{prefix}[{key}]" if prefix else key
        if isinstance(value, dict):
            items.extend(_flatten(value, full))
        elif isinstance(value, list):
            for i, el in enumerate(value):
                if isinstance(el, dict):
                    items.extend(_flatten(el, f"{full}[{i}]"))
                else:
                    items.append((f"{full}[{i}]", str(el)))
        elif value is None:
            continue
        elif isinstance(value, bool):
            items.append((full, "true" if value else "false"))
        else:
            items.append((full, str(value)))
    return items


def verify_stripe_signature(payload: bytes, sig_header: str, secret: str, tolerance: int = 300) -> bool:
    """Verify Stripe-Signature header (t=…,v1=…)."""
    if not secret or not sig_header:
        return False
    parts = dict(p.split("=", 1) for p in sig_header.split(",") if "=" in p)
    timestamp = parts.get("t", "")
    signatures = [v for k, v in (p.split("=", 1) for p in sig_header.split(",") if "=" in p) if k == "v1"]
    if not timestamp or not signatures:
        return False
    try:
        ts = int(timestamp)
    except ValueError:
        return False
    if abs(int(time.time()) - ts) > tolerance:
        return False
    signed = f"{timestamp}.".encode("utf-8") + payload
    expected = hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected, s) for s in signatures)


def _load_tokens() -> dict[str, Any]:
    if TOKENS_PATH.is_file():
        return json.loads(TOKENS_PATH.read_text(encoding="utf-8"))
    return {"tokens": {}}


def _save_tokens(data: dict[str, Any]) -> None:
    TOKENS_PATH.parent.mkdir(parents=True, exist_ok=True)
    TOKENS_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


def find_token_for_session(session_id: str) -> dict[str, Any] | None:
    store = _load_tokens()
    now = int(time.time())
    for rec in (store.get("tokens") or {}).values():
        if rec.get("session_id") == session_id and int(rec.get("expires_at") or 0) > now:
            if int(rec.get("downloads") or 0) < int(rec.get("max_downloads") or 25):
                return rec
    return None


def resolve_token(token: str) -> dict[str, Any] | None:
    store = _load_tokens()
    rec = (store.get("tokens") or {}).get(token)
    if not rec:
        return None
    if int(time.time()) > int(rec.get("expires_at") or 0):
        return None
    # Incomplete browser retries used to burn the quota — allow many attempts
    if int(rec.get("downloads") or 0) >= int(rec.get("max_downloads") or 25):
        return None
    return rec


def mark_download(token: str) -> None:
    store = _load_tokens()
    rec = (store.get("tokens") or {}).get(token)
    if not rec:
        return
    rec["downloads"] = int(rec.get("downloads") or 0) + 1
    rec["last_download_at"] = int(time.time())
    _save_tokens(store)


def reset_session_download_quota(session_id: str, *, max_downloads: int = 25) -> int:
    """Reset download counters for a session (e.g. after failed transfers)."""
    store = _load_tokens()
    n = 0
    for rec in (store.get("tokens") or {}).values():
        if rec.get("session_id") == session_id:
            rec["downloads"] = 0
            rec["max_downloads"] = max_downloads
            n += 1
    if n:
        _save_tokens(store)
    return n


def parse_byte_range(range_header: str | None, size: int) -> tuple[int, int] | None:
    """Parse a single HTTP Range bytes= start-end. Returns (start, end_inclusive) or None."""
    if not range_header or not range_header.startswith("bytes="):
        return None
    spec = range_header[6:].strip()
    if "," in spec:
        spec = spec.split(",", 1)[0].strip()
    if "-" not in spec:
        return None
    start_s, _, end_s = spec.partition("-")
    try:
        if start_s == "":
            # suffix: bytes=-N
            length = int(end_s)
            if length <= 0:
                return None
            start = max(0, size - length)
            end = size - 1
        else:
            start = int(start_s)
            end = int(end_s) if end_s else size - 1
    except ValueError:
        return None
    if start < 0 or start >= size or end < start:
        return None
    end = min(end, size - 1)
    return start, end


def iter_file_chunks(path: Path, start: int, end_inclusive: int, chunk: int = 64 * 1024):
    """Yield file bytes [start, end_inclusive] in chunks (streaming; no full read)."""
    length = end_inclusive - start + 1
    with path.open("rb") as fh:
        fh.seek(start)
        remaining = length
        while remaining > 0:
            block = fh.read(min(chunk, remaining))
            if not block:
                break
            remaining -= len(block)
            yield block


def issue_download_token(
    *,
    session_id: str,
    email: str,
    amount_total: int | None = None,
    currency: str = "gbp",
) -> dict[str, Any]:
    token = secrets.token_urlsafe(24)
    now = int(time.time())
    record = {
        "token": token,
        "session_id": session_id,
        "email": email,
        "amount_total": amount_total,
        "currency": currency,
        "created_at": now,
        "expires_at": now + TOKEN_TTL_SECONDS,
        "downloads": 0,
        "max_downloads": 25,
    }
    store = _load_tokens()
    store.setdefault("tokens", {})[token] = record
    _save_tokens(store)
    return record


def download_url_for_token(token: str) -> str:
    static = static_download_url()
    if static:
        return static
    base = public_base_url()
    if base:
        return f"{base}/api/xtalk/download?token={parse.quote(token)}"
    return f"(local) set XTALK_PUBLIC_BASE_URL then /api/xtalk/download?token={token}"


def append_sale(entry: dict[str, Any]) -> None:
    SOCIAL.mkdir(parents=True, exist_ok=True)
    line = json.dumps(entry, ensure_ascii=False)
    with SALES_LOG.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    with LEARNING_LOG.open("a", encoding="utf-8") as fh:
        fh.write(
            json.dumps(
                {
                    "date": entry.get("date") or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                    "topic": "xtalk-sale",
                    "format": "xtalk_stripe_sale",
                    "pipeline": "stripe_fulfill_xtalk",
                    "session_id": entry.get("session_id"),
                    "email": entry.get("email"),
                    "amount_total": entry.get("amount_total"),
                    "currency": entry.get("currency"),
                    "lesson": "xTalk Stripe sale — deliver Setup via token/email",
                },
                ensure_ascii=False,
            )
            + "\n"
        )


def pulse_desk_ping(entry: dict[str, Any]) -> None:
    """Prepend a short sale note to the Pulse Desk daily queue markdown."""
    SOCIAL.mkdir(parents=True, exist_ok=True)
    PULSE_QUEUE.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    email = entry.get("email") or "unknown"
    amount = entry.get("amount_total")
    currency = (entry.get("currency") or "gbp").upper()
    pounds = f"£{amount / 100:.2f}" if isinstance(amount, int) else "?"
    block = (
        f"\n### xTalk sale — {stamp}\n"
        f"- **{pounds} {currency}** · {email}\n"
        f"- session `{entry.get('session_id')}`\n"
        f"- download token issued · check `{FULFILL_QUEUE.name}` if email pending\n"
    )
    if PULSE_QUEUE.is_file():
        existing = PULSE_QUEUE.read_text(encoding="utf-8")
        if existing.lstrip().startswith("#"):
            # Insert after first heading block
            lines = existing.splitlines(keepends=True)
            insert_at = 1
            for i, line in enumerate(lines[1:], start=1):
                if line.startswith("#"):
                    insert_at = i
                    break
                if line.strip() == "":
                    insert_at = i + 1
                    break
            else:
                insert_at = min(3, len(lines))
            new = "".join(lines[:insert_at]) + block + "".join(lines[insert_at:])
        else:
            new = block + existing
    else:
        new = "# Pulse Desk daily queue\n" + block
    PULSE_QUEUE.write_text(new, encoding="utf-8")


def queue_manual_fulfillment(entry: dict[str, Any], download_url: str) -> None:
    SOCIAL.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).isoformat()
    chunk = (
        f"\n## Pending — {stamp}\n"
        f"- To: {entry.get('email')}\n"
        f"- Session: `{entry.get('session_id')}`\n"
        f"- Download: {download_url}\n"
        f"- Setup path: `{setup_path()}`\n"
        f"- Status: {'emailed' if entry.get('emailed') else 'NEEDS EMAIL'}\n"
    )
    if FULFILL_QUEUE.is_file():
        FULFILL_QUEUE.write_text(FULFILL_QUEUE.read_text(encoding="utf-8") + chunk, encoding="utf-8")
    else:
        FULFILL_QUEUE.write_text("# xTalk fulfillment queue\n" + chunk, encoding="utf-8")


def send_fulfillment_email(*, to_email: str, download_url: str, session_id: str) -> bool:
    """Send Setup link via Resend API or SMTP if configured. Returns True if sent."""
    if not to_email or "@" not in to_email:
        return False
    subject = "Your xTalk installer — Talk to Your Computer"
    license_key = license_key_for_session(session_id)
    body = (
        "Thanks for buying xTalk (Talk to Your Computer).\n\n"
        f"Download the Windows installer here (link expires in 7 days):\n{download_url}\n\n"
        "Your permanent license key (paste in xTalk after install):\n"
        f"{license_key}\n\n"
        "Gear → Enter license… or use Enter license when the trial ends.\n"
        "Install and open xTalk — speech is included, no API key needed.\n"
        "Optional: Gear → Speech settings → paste your own xAI key for direct billing.\n\n"
        "Support: reply to this email.\n"
        "Netwrx Solutions Limited — not affiliated with xAI or SpaceX.\n\n"
        f"Order ref: {session_id}\n"
    )
    resend_key = env("RESEND_API_KEY")
    from_addr = env("XTALK_FROM_EMAIL") or env("RESEND_FROM") or "xTalk <onboarding@resend.dev>"
    if resend_key:
        payload = json.dumps(
            {"from": from_addr, "to": [to_email], "subject": subject, "text": body}
        ).encode("utf-8")
        req = request.Request(
            "https://api.resend.com/emails",
            data=payload,
            headers={
                "Authorization": f"Bearer {resend_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with request.urlopen(req, timeout=60) as resp:
            resp.read()
        return True

    smtp_host = env("SMTP_HOST")
    smtp_user = env("SMTP_USER")
    smtp_pass = env("SMTP_PASSWORD")
    if smtp_host and smtp_user and smtp_pass:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = from_addr if "<" in from_addr else f"xTalk <{smtp_user}>"
        msg["To"] = to_email
        msg.set_content(body)
        port = int(env("SMTP_PORT") or "587")
        with smtplib.SMTP(smtp_host, port, timeout=60) as smtp:
            smtp.starttls()
            smtp.login(smtp_user, smtp_pass)
            smtp.send_message(msg)
        return True
    return False


def fulfill_checkout_session(session: dict[str, Any]) -> dict[str, Any]:
    """Core fulfill path for a Checkout Session object (paid)."""
    session_id = session.get("id") or ""
    email = (
        session.get("customer_details", {}) or {}
    ).get("email") or session.get("customer_email") or ""
    amount = session.get("amount_total")
    currency = session.get("currency") or "gbp"
    payment_status = session.get("payment_status") or ""
    if payment_status and payment_status not in ("paid", "no_payment_required"):
        raise RuntimeError(f"Session {session_id} not paid ({payment_status})")

    license_key = license_key_for_session(session_id)

    existing = find_token_for_session(session_id)
    if existing:
        dl = download_url_for_token(existing["token"])
        return {
            "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "session_id": session_id,
            "email": email or existing.get("email"),
            "amount_total": amount,
            "currency": currency,
            "token": existing["token"],
            "download_url": dl,
            "license_key": license_key,
            "emailed": False,
            "cached": True,
            "setup_exists": setup_path().is_file(),
        }

    token_rec = issue_download_token(
        session_id=session_id, email=email, amount_total=amount, currency=currency
    )
    dl = download_url_for_token(token_rec["token"])
    emailed = send_fulfillment_email(to_email=email, download_url=dl, session_id=session_id)
    entry = {
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "ts": datetime.now(timezone.utc).isoformat(),
        "session_id": session_id,
        "email": email,
        "amount_total": amount,
        "currency": currency,
        "token": token_rec["token"],
        "download_url": dl,
        "license_key": license_key,
        "emailed": emailed,
        "setup_exists": setup_path().is_file(),
    }
    append_sale(entry)
    pulse_desk_ping(entry)
    queue_manual_fulfillment(entry, dl)
    return entry


FULFILL_EVENTS = frozenset(
    {
        "checkout.session.completed",
        "checkout.session.async_payment_succeeded",
    }
)


def process_webhook_request(payload: bytes, sig_header: str) -> tuple[int, dict[str, Any]]:
    """Verify Stripe signature and fulfill. Returns (http_status, json_body)."""
    secret = webhook_secret()
    if not secret:
        return 503, {
            "error": "STRIPE_WEBHOOK_SECRET not configured",
            "hint": "Run stripe listen --forward-to … and paste the whsec_… into .env",
        }
    if not verify_stripe_signature(payload, sig_header, secret):
        return 400, {"error": "invalid signature"}
    try:
        event = json.loads(payload.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        return 400, {"error": "invalid JSON"}
    if not isinstance(event, dict):
        return 400, {"error": "invalid event"}
    try:
        result = handle_stripe_event(event)
    except Exception as exc:  # pragma: no cover - defensive
        return 500, {"error": str(exc)}
    return 200, {
        "received": True,
        "type": event.get("type"),
        "fulfilled": result is not None,
        "result": result,
    }


def handle_stripe_event(event: dict[str, Any]) -> dict[str, Any] | None:
    etype = event.get("type") or ""
    if etype not in FULFILL_EVENTS:
        return None
    session = event.get("data", {}).get("object") or {}
    if not isinstance(session, dict):
        return None
    # Payment Links / Checkout: only fulfill paid (or no-payment) sessions
    status = session.get("payment_status") or ""
    if status and status not in ("paid", "no_payment_required"):
        return None
    return fulfill_checkout_session(session)


def payment_link_thanks_url(base: str | None = None) -> str:
    root = (base or public_base_url()).rstrip("/")
    if not root:
        raise RuntimeError("XTALK_PUBLIC_BASE_URL required for Payment Link redirect")
    return f"{root}/ui/xtalk/thanks.html?session_id={{CHECKOUT_SESSION_ID}}"


def payment_link_success_url(*, prefer_static: bool = True, base: str | None = None) -> str:
    """
    Post-checkout redirect.

    Prefer the static GitHub installer URL — Cloudflare quick tunnels die whenever
    the PC sleeps or the stack stops, which leaves buyers on a dead thanks page.
    """
    if prefer_static:
        static = static_download_url()
        if static:
            return static.rstrip("/")
    return payment_link_thanks_url(base)


def configure_payment_link_redirect(
    payment_link_id: str,
    *,
    base: str | None = None,
    prefer_static: bool = True,
    redirect_url: str | None = None,
) -> dict[str, Any]:
    """Point a Payment Link at GitHub (default) or the thanks page after pay."""
    url = (redirect_url or payment_link_success_url(prefer_static=prefer_static, base=base)).strip()
    return stripe_request(
        "POST",
        f"/payment_links/{payment_link_id}",
        data={
            "after_completion": {
                "type": "redirect",
                "redirect": {"url": url},
            }
        },
    )
