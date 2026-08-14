# Sell and publish — xTalk (Talk to Your Computer)

Standalone Windows dictation bar. Buyers pay for the app; **speech is included** via a hosted STT proxy. Optional BYOK for power users (direct xAI billing + live streaming).

## Product facts

| Item | Value |
|------|--------|
| Store title | **Talk to Your Computer** |
| Brand | **xTalk** |
| App | Floating always-on-top mic → STT → paste into focused text box |
| Speech (default) | Hosted STT proxy (`https://xtalk-stt-proxy.scott-2e7.workers.dev`) — no buyer key |
| Speech (optional) | BYOK → Windows **User** env `XAI_API_KEY` → direct `api.x.ai` |
| Prefs | `%LocalAppData%\xTalk\prefs.json` (no secrets) |
| Binary | `xtalk.exe` |
| Installer | `dist/xai-dictation/xTalk-Setup.exe` |
| Buyer download (canonical) | https://github.com/cyberbob4269/xtalk/releases/download/v1.0.3/xTalk-Setup.exe — **7-day free trial**, same installer as paid |
| Trial | 7 days full dictation (speech included); clock stored in `%LocalAppData%\xTalk\prefs.json` + HKCU `XTALK_TRIAL_STARTED` |
| Paid unlock | Permanent license key on thanks page / email; paste via Gear → **Enter license…** (HKCU `XTALK_LICENSE` + prefs `license`) |
| Company / bank | Netwrx Solutions Limited → Monzo Business (payouts home, not checkout) |
| Price v1 | £14.99 one-time (or £9.99 launch week) |

## Build the Setup.exe

```powershell
# From repo root (Windows)
.\scripts\build_xai_dictation.ps1
# Exe only:
.\scripts\build_xai_dictation.ps1 -SkipInno
```

Needs: Python 3.11+, pip, [Inno Setup 6](https://jrsoftware.org/isinfo.php) for the installer.

**SmartScreen:** unsigned builds show “Windows protected your PC / Unknown publisher”. That is expected until Netwrx buys an OV code signing cert. Testers: **More info → Run anyway**. Full FAQ + signing checklist: [SMARTSCREEN.md](SMARTSCREEN.md).

Optional signing (skip if no cert — CI/local still work):

```powershell
$env:XTALK_SIGN_SUBJECT = "Netwrx Solutions Limited"
# USB token / store cert thumbprint alternatively: $env:XTALK_SIGN_CERT_THUMBPRINT = "..."
.\scripts\build_xai_dictation.ps1
```

First launch opens the dictation bar directly. **7-day free trial** — full dictation with included speech. Gear shows days remaining. After trial: buy on Stripe or paste license from thanks page. Gear → **Speech settings…** for optional BYOK or to return to included speech.

## Hosted STT proxy (operator)

Deploy `workers/stt-proxy/` to Cloudflare Workers. Set `XAI_API_KEY` as a Worker secret — never in the client or this repo. See `workers/stt-proxy/README.md`.

## Payment (v1 locked)

| Rank | Rail | Role |
|------|------|------|
| **1** | **Stripe Payment Link** (live) | £14.99 https://buy.stripe.com/8x26oHg5U0Fn6pI8Pubo400 · launch £9.99 https://buy.stripe.com/fZu9ATcTI87PbK26Hmbo401 |
| **1b** | **Gumroad** | When authorized — pay → automatic download of `xTalk-Setup.exe` |
| Optional | **itch.io** | Parallel listing, same file |
| Bank | **Monzo Business** | Where Netwrx receives payouts — not the storefront |
| **v1.5** | Stripe webhook + token download | `src/xtalk_stripe.py` + `/api/stripe/webhook` — set `XTALK_PUBLIC_BASE_URL` + Resend/SMTP |
| Later | Lemon Squeezy / Paddle / Microsoft Store | MoR / Store discovery |
| Avoid | Bare Monzo pay link, QR-only, manual email of exe | No reliable auto-delivery |

### Gumroad checklist

1. Create product **Talk to Your Computer** (brand: xTalk).
2. Upload `xTalk-Setup.exe` as the digital file.
3. Price £14.99 (or £9.99 launch week).
4. Description must say: **speech included**; optional BYOK for direct xAI billing.
5. Support email / refund policy (14 days if Setup fails).
6. Payouts → Netwrx bank (Monzo Business).
7. Not affiliated with xAI or SpaceX.

### Listing copy (paste-ready)

See [listing/GUMROAD_LISTING.md](listing/GUMROAD_LISTING.md).

### Tag hooks

1. **Talk to your computer.**
2. Your voice. Any text box. Speech included.
3. Not a chatbot — text lands where the cursor is.

## Ads / discovery (light)

- Gumroad Discover + itch tags (`productivity`, `accessibility`, `windows`, `ai`, `dictation`).
- Short demo: cold open on “Talk to your computer.” → text appears in Notepad.
- Soft launch only after a real test-buy.

## Dev vs buyer keys

| Mode | STT path |
|------|----------|
| Buyer / frozen exe (default) | Hosted proxy — no key |
| Buyer BYOK | User env `XAI_API_KEY` → direct api.x.ai |
| Dev from repo | User env, else process env, else project `.env` fallback |

Never bake keys into the installer or commit them.

## What stays in Skunk Foundry (desktop)

Scottish accent mode, slower endpointing, and Scots keyterms stay in **Skunk Foundry on the desktop**. They are not part of the sold xTalk product.

## Related skills

- `desktop-byok-onboarding` — optional BYOK wizard pattern
- `sellable-windows-product-launch` — Gumroad/itch/Stripe publish checklist
- SmartScreen / code signing — [SMARTSCREEN.md](SMARTSCREEN.md)
