# xTalk release notes

**Canonical download (do not change — Stripe / thanks pages point here):**  
https://github.com/cyberbob4269/vera-home-local/releases/download/xtalk-setup-v1/xTalk-Setup.exe

Tag stays `xtalk-setup-v1`; replace the `xTalk-Setup.exe` asset in place so Payment Links keep working.

## 1.0.2 — 2026-07-15 (candidate final)

Much better live dictation path. Treat as ship candidate pending Stripe payment-side double-check.

- Live xAI streaming STT types into the focused caret box as you speak
- **Finish skips second convert** when live text is already in the box (no more “Transcribing with xAI…” re-pass)
- Stream abandoned quickly after live-only finish (no wasted file STT)
- Scottish accent mode, hold-back live commits, append-only typing
- Single-instance mutex; Startup should prefer installed `xtalk.exe`

## 1.0.1 — 2026-07-14

- Live typing into focused box (append-only)
- Finish does not paste again if live already typed
- Fixes repeated text from STT rewrites
- Single-instance guard

Unsigned builds — SmartScreen: More info → Run anyway until OV signing.

## Live typing toggle (gear)

- **OFF (default)** — classic first version: record → xAI file STT → paste once at end. No mid-stream typing.
- **ON** — live into the box, but only after xAI **locked** finals (is_final / speech_final). Interim guesses are ignored (xAI guidance: interim text may change). No duplicate paste at end when live already typed.

