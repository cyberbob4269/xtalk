# xTalk release notes

**Canonical download (do not change — Stripe / thanks pages point here):**  
https://github.com/cyberbob4269/xtalk/releases/download/v1.0.3/xTalk-Setup.exe

Public release tag is `v1.0.3` on `cyberbob4269/xtalk`. Point Stripe / thanks pages at that `xTalk-Setup.exe` asset.

Source backup: https://github.com/cyberbob4269/xtalk

## 1.0.4 — ship candidate (included speech)

- **Speech included** — first launch no longer blocks on an API key
- Hosted STT proxy for buyers without `XAI_API_KEY`; optional BYOK still uses `api.x.ai`
- Scottish accent mode **removed** from this product (stays in Skunk Foundry on desktop)

## 1.0.3 — 2026-07-16 (test / ship candidate)

User confirmed working (2026-07-16). Saved for restart.

- **Gear → Live typing into box** — OFF = classic paste-at-end (default); ON = type only xAI locked finals (no interim random words; no end paste if already typed)
- One **trailing space** after each finished take (next dictation won’t bunch)
- **X button keeps the bar visible** (no accidental vanish); Hide via gear → Hide to tray; Quit via gear
- Restart helper: `tools/xai-dictation/restart_xtalk.ps1`
- Install: `%LOCALAPPDATA%\xTalk\xtalk.exe`
- Source: https://github.com/cyberbob4269/xtalk
- Buyer download (Stripe-safe, do not change URL): https://github.com/cyberbob4269/xtalk/releases/download/v1.0.3/xTalk-Setup.exe

## 1.0.2 — 2026-07-15

- Live typing + finish skips second STT when already typed
- Scottish accent mode, append-only, single-instance

## 1.0.1 — 2026-07-14

- Live typing into focused box; finish does not re-paste; single-instance

Unsigned builds — SmartScreen: More info → Run anyway until OV signing.
