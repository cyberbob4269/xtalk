# xTalk — Talk to Your Computer

Windows floating dictation bar. Record → xAI Speech-to-Text → paste into the focused text box.

## Dev launch

```powershell
# From vera-home, with XAI_API_KEY in User env or .env
.\.venv\Scripts\pythonw.exe tools\xai-dictation\dictation_bar.py
```

First run without a key opens the glossy BYOK wizard (`setup_wizard.py`).

## Sellable build

See [docs/xai-dictation/SELL-AND-PUBLISH.md](../../docs/xai-dictation/SELL-AND-PUBLISH.md).

```powershell
.\scripts\build_xai_dictation.ps1
# → dist\xai-dictation\app\xtalk.exe
# → dist\xai-dictation\xTalk-Setup.exe  (if Inno Setup installed)
```

## Layout

| File | Role |
|------|------|
| `dictation_bar.py` | Main overlay + tray |
| `text_format.py` | Strip punctuation; pad spaces on paste |
| `setup_wizard.py` | Glossy black BYOK onboarding |
| `config.py` | User env keys + `%LocalAppData%\xTalk` prefs |
| `providers.py` | xAI live / ElevenLabs stub |
| `packaging/` | PyInstaller + Inno Setup |

## Paste / live preview (shipping defaults)

- Pasted text has **no punctuation** and a **space on each side** (e.g. ` hello world `).
- While recording, interim STT text streams into the bar via xAI WebSocket STT (`interim_results`); falls back to file STT if the stream is unavailable.
