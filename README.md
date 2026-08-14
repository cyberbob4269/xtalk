# xTalk — Talk to Your Computer

Windows dictation bar powered by **xAI speech-to-text**. **7-day free trial** on the public installer — full dictation with **speech included**. Buy on Stripe to unlock permanently (license key on thanks page). Optional **bring-your-own-key (BYOK)** for power users who want direct xAI billing and live WebSocket streaming. One-time Stripe purchase (Netwrx Solutions Limited, UK).

**Version:** 1.0.3 (2026-07-16 test / ship candidate)

## Canonical buyer download (do not change — Stripe / thanks pages)

https://github.com/cyberbob4269/xtalk/releases/download/v1.0.3/xTalk-Setup.exe

This repo is the **product source**. The public installer is the GitHub Release asset at the URL above (tag `v1.0.3`, release page: https://github.com/cyberbob4269/xtalk/releases/tag/v1.0.3). Same file for trial and paid buyers; Stripe unlock is a license key, not a separate download.

## Layout

| Path | Role |
|------|------|
| `tools/xai-dictation/` | Floating bar UI, live type, Win32 inject |
| `src/xai_stt.py` / `xai_stt_stream.py` | File + streaming STT |
| `src/stt_routing.py` | BYOK vs hosted proxy routing |
| `workers/stt-proxy/` | Cloudflare Worker source (deploy separately) |
| `scripts/build_xai_dictation.ps1` | PyInstaller + Inno Setup |
| `docs/xai-dictation/` | Release notes, Stripe runbook, SmartScreen |
| `ui/xtalk/` | Thanks / download pages |
| `tests/` | Live-type + STT unit tests |

## Dev run (Windows)

```powershell
cd tools\xai-dictation
# from repo root with venv that has requirements
..\..\ .venv\Scripts\python.exe tools\xai-dictation\dictation_bar.py
```

Prefer installed: `%LOCALAPPDATA%\xTalk\xtalk.exe`

First launch opens the dictation bar and starts a **7-day trial**. Gear menu shows trial days remaining. After trial, dictation stops until you buy (£14.99 Stripe) or paste your license key (Gear → Enter license…). No API key required during trial. Gear → **Speech settings…** for optional BYOK.

## Hosted STT proxy

When no `XAI_API_KEY` is set in Windows User env, file STT uses the hosted proxy (`https://xtalk-stt-proxy.scott-2e7.workers.dev` by default). Deploy the Worker from `workers/stt-proxy/` — see its README. **Never** commit `XAI_API_KEY` to this repo or bake it into the client.

Override proxy URL (dev/staging): Windows User env `XTALK_STT_PROXY_URL`.

## Build installer

```powershell
.\scripts\build_xai_dictation.ps1 -SkipSign
```

Output: `dist/xai-dictation/xTalk-Setup.exe`

## Honesty notes

- Unsigned builds → SmartScreen “Unknown publisher” until OV signing.
- Never point Stripe success URLs at ephemeral `*.trycloudflare.com` tunnels.
