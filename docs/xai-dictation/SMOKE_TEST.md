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

1. Launch Start Menu **xTalk** (or `%LocalAppData%\xTalk\xtalk.exe`) — bar should appear **without** a blocking key wizard
2. Open Notepad → focus → click mic → speak → expect text (included speech via hosted proxy)
3. Focus Cursor chat → same
4. Mid-record switch window → pause + stop bleep
5. Gear → Speech settings / Start with Windows
6. Optional: paste BYOK `xai-…` key in Speech settings → live streaming mode should work when live typing is ON

## Notes

- Stale long User-env `XAI_API_KEY` values (>256 chars) are ignored.
- SmartScreen may warn on unsigned Setup — expected for v1.
- Hosted proxy must be deployed (`workers/stt-proxy/`) for included speech in production.
