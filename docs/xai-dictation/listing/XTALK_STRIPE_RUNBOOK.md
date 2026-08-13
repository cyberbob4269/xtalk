# Skill memory — xTalk Stripe fulfillment + refunds

Use when repeating paid delivery for xTalk / Talk to Your Computer.

## Skills & tools used

| Skill / tool | Role |
|--------------|------|
| Stripe MCP (`stripe_api_read` / `stripe_api_write`) | Products, Prices, Payment Links, Coupons |
| `scripts/social/sync_stripe_env.py` | Windows User env / `--set` → `.env` |
| `scripts/social/stripe_cli_setup_webhook.py` | Stripe CLI login + `whsec_` sync |
| `scripts/social/stripe_xtalk_webhook_server.py` | `:8787` webhook + thanks + download |
| `scripts/social/stripe_fulfill_xtalk.py` | Status, fulfill session, `--configure-links` |
| `scripts/social/xtalk_fulfillment_stack.ps1` | Server + cloudflared + `stripe listen --live` |
| Cloudflare quick tunnel | Ephemeral `XTALK_PUBLIC_BASE_URL` |
| GitHub Release `v1.0.3` | Durable `XTALK_STATIC_DOWNLOAD_URL` |
| `src/xtalk_stripe.py` | Tokens, sales log, stream + Range downloads, refunds via API |

## Happy path (repeat)

1. Secret in User env `stripe_API_secret` → `sync_stripe_env.py`
2. `stripe_cli_setup_webhook.py` (browser approve once / 90 days)
3. Start stack; set `XTALK_PUBLIC_BASE_URL` to tunnel; `--configure-links`
4. Also set `XTALK_STATIC_DOWNLOAD_URL` to GitHub Release asset (survives tunnel drops)
5. `stripe_fulfill_xtalk.py --configure-links` — **defaults to GitHub download** as the Stripe success redirect (no dead trycloudflare pages). Use `--configure-links --thanks` only when a live tunnel is intentionally up.
6. Run one internal test checkout on the launch Payment Link; confirm download resolves to the GitHub Release installer.

## Refund a live test-buy

```python
from src.xtalk_stripe import stripe_request
stripe_request("POST", "/refunds", data={
  "payment_intent": "pi_...",
  "reason": "requested_by_customer",
})
```

Find `payment_intent` from Checkout Session (`cs_live_...`) via `GET /checkout/sessions/{id}`.

## Download failures (learned 2026-07-13)

- Cloudflare quick tunnel + loading full 31 MB into RAM → browser “Check internet connection” / dies near end.
- Fix: stream 64 KiB chunks + `Accept-Ranges` / HTTP 206.
- Retries burned `max_downloads=5` → raised to 25; `reset_session_download_quota(session_id)`.
- Prefer **static GitHub Release URL** for reliability; token URL redirects if `XTALK_STATIC_DOWNLOAD_URL` set.
- Thanks page (`ui/xtalk/thanks.html`) always shows a GitHub direct-download fallback so a dead Cloudflare tunnel cannot strand a buyer after checkout.

## SmartScreen (learned 2026-07-13)

- **Unsigned** `xTalk-Setup.exe` → Defender SmartScreen “Windows protected your PC” / **Publisher: Unknown publisher**. Root cause: no Authenticode signature + new download reputation.
- **Buyer/test bypass:** SmartScreen → **More info** → **Run anyway**. Document in listings until signed.
- **Proper fix:** OV code signing cert for Netwrx Solutions Limited; wire via `XTALK_SIGN_*` env + `scripts/build_xai_dictation.ps1` (optional — builds stay unsigned if unset).
- **Reputation:** signed OV + clean downloads build trust over time; EV reduces friction historically but costs more — OV first for a £15 indie app.
- Detail: `docs/xai-dictation/SMARTSCREEN.md`

## IDs (Netwrx)

- Product `prod_Us6KBSKGSEFRWZ`
- £14.99 `price_1TsM8HDHa6mDnQGTwBpLBaH3` · £9.99 `price_1TsMoZDHa6mDnQGTg3muhGTL`
- Links: full `plink_1TsMEIDHa6mDnQGTfnIGps3i` · launch `plink_1TsMoqDHa6mDnQGTgKNpaINi`
- Canonical installer: https://github.com/cyberbob4269/xtalk/releases/download/v1.0.3/xTalk-Setup.exe

## Docs

- `docs/xai-dictation/listing/STRIPE_WEBHOOK.md`
- `docs/xai-dictation/listing/FREE_ACQUISITION_STRATEGY.md`
- `docs/xai-dictation/listing/SOFT_LAUNCH.md`
- `docs/xai-dictation/SMARTSCREEN.md`
