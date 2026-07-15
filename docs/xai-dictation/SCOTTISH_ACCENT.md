# xTalk — Scottish accent / accuracy mode

Default profile is **Scottish English** (slower live typing for fewer wrong words).

## What changed (v1.0.1)

| Change | Why |
|--------|-----|
| Longer silence endpointing + Smart Turn | Mid-sentence pauses (common when thinking) no longer cut the phrase early |
| Scottish keyterms (`aye`, `wee`, `ken`, …) | Bias STT toward Scots / UK vocabulary |
| ~600 ms live hold-back + whole-word commits | Don’t type unstable guesses; wait until a word settles |
| Gear → **Scottish accent mode** | Toggle on/off |
| Thanks page GitHub fallback | Dead Cloudflare tunnel can’t strand a buyer |
| Startup prefers installed `xtalk.exe` | Avoids dual pythonw copies |

## How to test (no paid API needed for unit tests)

```powershell
cd C:\Users\Vera-at-home\projects\vera-home
.\.venv\Scripts\python.exe -m pytest tests\test_xtalk_live_type.py tests\test_xtalk_text_format.py -q
```

## Live accent test (needs your xAI key)

1. Quit every xTalk / `dictation_bar` process.
2. Launch: `.\.venv\Scripts\pythonw.exe tools\xai-dictation\dictation_bar.py`
3. Gear → confirm **✓ Scottish accent mode**.
4. Click a Notepad box, click mic, speak a short Scottish phrase slowly (e.g. “Aye, the wee box is working fine”).
5. Expect: words appear a beat later; tip shows `Listening (Scottish English)…`; finish says `Done` without re-pasting.

Rebuild installer when shipping: `.\scripts\build_xai_dictation.ps1` then replace GitHub release asset.
