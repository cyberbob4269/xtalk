# Stripe API — xTalk product automation

Connected account: **Netwrxsolutions** (`acct_1OFMQeDHa6mDnQGT`)  
Dashboard keys: https://dashboard.stripe.com/acct_1OFMQeDHa6mDnQGT/apikeys

## Live product

| Field | Value |
|-------|--------|
| Product ID | `prod_Us6KBSKGSEFRWZ` |
| Name | xTalk — Windows dictation · bring your own xAI key |
| Price (full) | `price_1TsM8HDHa6mDnQGTwBpLBaH3` — **£14.99** |
| Price (launch) | `price_1TsMoZDHa6mDnQGTg3muhGTL` — **£9.99** |
| Payment Link (full) | `plink_1TsMEIDHa6mDnQGTfnIGps3i` |
| **Buy URL £14.99** | https://buy.stripe.com/8x26oHg5U0Fn6pI8Pubo400 |
| Payment Link (launch) | `plink_1TsMoqDHa6mDnQGTgKNpaINi` |
| **Buy URL £9.99** | https://buy.stripe.com/fZu9ATcTI87PbK26Hmbo401 |
| Dashboard | https://dashboard.stripe.com/products/prod_Us6KBSKGSEFRWZ |

State file: `data/social/xtalk_stripe_state.json`

## Fulfillment (wired)

Full runbook: **[STRIPE_WEBHOOK.md](STRIPE_WEBHOOK.md)**

```
Buyer → Payment Link → checkout.session.completed
      → POST /api/stripe/webhook  (Vera :8765 or standalone :8787)
      → token + sales log + Pulse Desk ping + optional email
      → GET /api/xtalk/download?token=…  OR thanks page
```

| Piece | Path |
|-------|------|
| Core | `src/xtalk_stripe.py` |
| Standalone server | `python scripts/social/stripe_xtalk_webhook_server.py` |
| Stripe CLI listen | `scripts/social/stripe_xtalk_webhook_listen.ps1` |
| Sync keys | `python scripts/social/sync_stripe_env.py --set KEY=…` |
| CLI fulfill | `python scripts/social/stripe_fulfill_xtalk.py --status` |
| Point links at thanks | `… stripe_fulfill_xtalk.py --configure-links` |
| Product sync | `python scripts/social/stripe_sync_xtalk.py --apply` |
| Thanks UI | `ui/xtalk/thanks.html` |
| Sales log | `data/social/xtalk_sales.jsonl` |

### Env (add to `.env`)

```
STRIPE_SECRET_KEY=rk_live_…   # preferred restricted key
STRIPE_WEBHOOK_SECRET=whsec_…
XTALK_PUBLIC_BASE_URL=https://your-stable-host.example   # optional — thanks page on a stable host
XTALK_STATIC_DOWNLOAD_URL=https://github.com/cyberbob4269/xtalk/releases/download/v1.0.3/xTalk-Setup.exe
XTALK_FULFILL_SECRET=long-random
RESEND_API_KEY=                     # optional auto-email
XTALK_FROM_EMAIL=xTalk <sales@yourdomain>
# or SMTP_HOST / SMTP_USER / SMTP_PASSWORD / SMTP_PORT
```

### Local webhook test (no public URL yet)

```powershell
stripe listen --forward-to localhost:8765/api/stripe/webhook
# then:
python scripts/social/stripe_fulfill_xtalk.py --session cs_live_...
```

## Scripts

| Script | Role |
|--------|------|
| `stripe_sync_xtalk.py --apply` | Push `STRIPE_BLURB.md` → Product description |
| `stripe_sync_xtalk.py --apply --ensure-launch-price` | Ensure £9.99 price exists |
| `stripe_fulfill_xtalk.py` | Fulfill session / event / status |
| `xtalk_demo_60s_imagine.py` | 4×15s Grok clips → `xtalk-demo-60s.mp4` |

## Demo Short

See [DEMO_60S_GROK.md](DEMO_60S_GROK.md). Grok Imagine maxes at **15s/clip** — we stitch four clips.

## Security

- Prefer restricted API key (`rk_`) over `sk_`.
- Never commit secrets. Live mode — treat writes carefully.
