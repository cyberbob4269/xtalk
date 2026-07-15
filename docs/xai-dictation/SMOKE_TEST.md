# xTalk smoke test — 2026-07-12

## Automated (PASS)

| Check | Result |
|-------|--------|
| `xTalk-Setup.exe` builds | PASS — 31.4 MB |
| Silent install → `%LocalAppData%\xTalk\xtalk.exe` | PASS |
| AppData folder is `xTalk` (not `xAI-Dictation`) | PASS |
| Prefs defaults have **no** API key fields | PASS |
| `xtalk.exe` process starts (windowed) | PASS — ran 4s then stopped |
| Provider registry xAI + ElevenLabs stub | PASS |

## Manual (buyer / you)

Do once before Gumroad ads:

1. Launch Start Menu **xTalk** (or `%LocalAppData%\xTalk\xtalk.exe`)
2. If wizard appears: paste a real **short** `xai-…` API key from console.x.ai (not an OAuth token)
3. Open Notepad → focus → click mic → speak → expect text
4. Focus Cursor chat → same
5. Mid-record switch window → pause + stop bleep
6. Gear → Change API key / Start with Windows

## Notes

- Stale long User-env `XAI_API_KEY` values (>256 chars) are ignored so the wizard can collect a real API key.
- SmartScreen may warn on unsigned Setup — expected for v1.
