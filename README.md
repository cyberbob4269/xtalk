# xTalk — Talk to Your Computer

Windows dictation bar powered by **xAI speech-to-text** (BYOK). Live typing into the focused caret; Scottish accent profile; one-time Stripe purchase (Netwrx Solutions Limited).

**Version:** 1.0.3 (2026-07-16 test / ship candidate)

## Canonical buyer download (do not change — Stripe / thanks pages)

https://github.com/cyberbob4269/vera-home-local/releases/download/xtalk-setup-v1/xTalk-Setup.exe

This repo is the **product source backup**. Until Payment Links are intentionally retargeted, keep shipping the installer asset at the URL above (same tag/name).

## Layout

| Path | Role |
|------|------|
| `tools/xai-dictation/` | Floating bar UI, live type, Win32 inject |
| `src/xai_stt.py` / `xai_stt_stream.py` | File + streaming STT |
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

## Build installer

```powershell
.\scripts\build_xai_dictation.ps1 -SkipSign
```

Output: `dist/xai-dictation/xTalk-Setup.exe`

## Honesty notes

- Unsigned builds → SmartScreen “Unknown publisher” until OV signing.
- Never point Stripe success URLs at ephemeral `*.trycloudflare.com` tunnels.
