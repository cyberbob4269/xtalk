# Finish xTalk Stripe webhook (our own fulfillment)

Stripe takes payment. **This stack** delivers `xTalk-Setup.exe`.

## Pieces

| Piece | Role |
|-------|------|
| `src/xtalk_stripe.py` | Verify signature, issue token, log sale, email, Pulse Desk |
| `scripts/social/stripe_xtalk_webhook_server.py` | Standalone HTTP on **:8787** (webhook + download + thanks) |
| Vera `:8765` | Same routes on the main app server |
| `scripts/social/stripe_xtalk_webhook_listen.ps1` | Stripe CLI → localhost:8787 |
| `scripts/social/sync_stripe_env.py` | Copy keys into `.env` |

## One-time setup (15 minutes)

### 1. API key

Dashboard → [API keys](https://dashboard.stripe.com/apikeys) → create a **restricted** key (`rk_live_…`) with:

- Checkout Sessions: Read  
- Payment Links: Write (for `--configure-links`)  
- Products / Prices: Write (for sync script)  
- Webhooks: optional (CLI uses listen secret)

```powershell
# From repo root (Windows)
.\.venv\Scripts\python.exe scripts\social\sync_stripe_env.py --set STRIPE_SECRET_KEY=rk_live_YOUR_KEY
```

### 2. Local webhook (dev / first live test)

Install [Stripe CLI](https://stripe.com/docs/stripe-cli), then:

```powershell
stripe login
.\scripts\social\stripe_xtalk_webhook_listen.ps1
```

Copy the printed `whsec_…` into `.env`:

```powershell
.\.venv\Scripts\python.exe scripts\social\sync_stripe_env.py --set STRIPE_WEBHOOK_SECRET=whsec_...
```

Restart the listen script so the server picks up the secret.

### 3. Delivery URL (pick one)

**A — Public thanks page (best)**  
Tunnel or host Vera/webhook server with HTTPS, then:

```powershell
.\.venv\Scripts\python.exe scripts\social\sync_stripe_env.py --set XTALK_PUBLIC_BASE_URL=https://your-host.example
.\.venv\Scripts\python.exe scripts\social\stripe_fulfill_xtalk.py --configure-links
```

Buyers redirect to `/ui/xtalk/thanks.html?session_id={CHECKOUT_SESSION_ID}` and get a download button.

**B — Static installer URL (recommended — production default)**  
Point buyers at the GitHub Release asset:

```powershell
.\.venv\Scripts\python.exe scripts\social\sync_stripe_env.py --set XTALK_STATIC_DOWNLOAD_URL=https://github.com/cyberbob4269/xtalk/releases/download/v1.0.3/xTalk-Setup.exe
```

Webhook still logs the sale; email (if configured) sends that URL.

### 4. Email (optional but recommended)

```powershell
.\.venv\Scripts\python.exe scripts\social\sync_stripe_env.py `
  --set RESEND_API_KEY=re_... `
  --set "XTALK_FROM_EMAIL=xTalk <sales@yourdomain.com>"
```

Without email, check `data/social/xtalk_fulfillment_queue.md` after each sale.

### 5. Live Dashboard webhook (production)

When you have a stable public URL:

1. Dashboard → Developers → Webhooks → Add endpoint  
2. URL: `https://your-host/api/stripe/webhook`  
3. Events: `checkout.session.completed`, `checkout.session.async_payment_succeeded`  
4. Copy signing secret → `STRIPE_WEBHOOK_SECRET`

## Verify

```powershell
.\.venv\Scripts\python.exe scripts\social\stripe_fulfill_xtalk.py --status
.\.venv\Scripts\python.exe -m pytest tests\test_xtalk_stripe.py -q
```

Do a real £9.99 test-buy on the launch link while `stripe listen` is running. Confirm:

- `data/social/xtalk_sales.jsonl` grows  
- Pulse Desk queue gets a sale note  
- Thanks page or email yields `xTalk-Setup.exe`

## Buy links (live)

| Price | URL |
|-------|-----|
| £14.99 | https://buy.stripe.com/8x26oHg5U0Fn6pI8Pubo400 |
| £9.99 launch | https://buy.stripe.com/fZu9ATcTI87PbK26Hmbo401 |
| Buyer installer | https://github.com/cyberbob4269/xtalk/releases/download/v1.0.3/xTalk-Setup.exe |

## Free acquisition (10-sale push)

See [FREE_ACQUISITION_STRATEGY.md](FREE_ACQUISITION_STRATEGY.md).

## Soft launch copy

See [SOFT_LAUNCH.md](SOFT_LAUNCH.md).

## Fulfillment stack (dev / webhook testing only)

For local webhook testing, `xtalk_fulfillment_stack.ps1` can run the server plus a Cloudflare quick tunnel. **Do not point buyer-facing Stripe success URLs at ephemeral `*.trycloudflare.com` hosts** — use `--configure-links` with `XTALK_STATIC_DOWNLOAD_URL` set to the GitHub Release installer above.
