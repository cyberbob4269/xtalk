# xTalk — Talk to Your Computer

Windows floating dictation bar. Record → xAI Speech-to-Text → paste into the focused text box.

## Dev launch

```powershell
# From repo root, with optional XAI_API_KEY in User env for BYOK / live streaming
.\.venv\Scripts\pythonw.exe tools\xai-dictation\dictation_bar.py
```

First launch opens the bar directly — **speech is included** (hosted STT proxy). Gear → **Speech settings…** for optional BYOK.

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
| `setup_wizard.py` | Speech settings (included default, optional BYOK) |
| `config.py` | User env keys + `%LocalAppData%\xTalk` prefs |
| `providers.py` | xAI live / ElevenLabs stub |
| `packaging/` | PyInstaller + Inno Setup |

## Paste / live preview (shipping defaults)

- Pasted text has **no punctuation** and a **space on each side** (e.g. ` hello world `).
- While recording, interim STT text streams into the bar via xAI WebSocket STT when BYOK key is set; otherwise classic file STT via included speech at end of utterance.
