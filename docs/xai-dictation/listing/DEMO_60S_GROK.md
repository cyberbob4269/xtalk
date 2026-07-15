# xTalk — 60-second demo (Grok Imagine)

Grok Imagine video is **max 15 seconds per clip**. This storyboard is four **15s** vertical clips (9:16 · **720p** — Imagine rejected 1080p for this model) you stitch into ~60s with ffmpeg.

**Output:** `data/social/xai-imagine/xtalk-demo-60s.mp4` (generated via `scripts/social/xtalk_demo_60s_imagine.py`)

**Disclosure on publish:** “AI artist concept — product UI dramatized.”

**Buy URL £14.99:** https://buy.stripe.com/8x26oHg5U0Fn6pI8Pubo400  
**Buy URL launch £9.99:** https://buy.stripe.com/fZu9ATcTI87PbK26Hmbo401  

## Full 60s VO / on-screen arc

| Time | Beat |
|------|------|
| 0–15s | Cold open: dark desk, floating mic bar, title **Talk to your computer.** |
| 15–30s | Click mic → speak → text appears in Notepad |
| 30–45s | Same in Cursor / browser — any focused box |
| 45–60s | BYOK wizard flash → price £14.99 / launch £9.99 → Buy |

## Clip prompts (paste into `xai_imagine.py video --youtube --duration 15`)

### Clip A — cold open (`xtalk-demo-a-open`)

```
Cinematic vertical phone ad, 9:16 fullscreen, fills the frame, no black bars, no letterboxing.
Dark modern Windows desktop at night, glossy black floating dictation mic bar near the top of the screen,
subtle cyan mic glow. Bold clean title text appears once: Talk to your computer. Minimal motion,
slow push-in on the mic bar, premium tech commercial look, photoreal UI, no logos of other brands,
no SpaceX, no xAI logo.
```

### Clip B — Notepad paste (`xtalk-demo-b-notepad`)

```
Cinematic vertical product demo, 9:16 fullscreen, no letterboxing. Windows Notepad window in focus,
dark theme desk. A glossy black floating mic bar above it lights up. Words appear in Notepad as if
spoken aloud: Talk to your computer. Text types in smoothly. Photoreal UI screen recording aesthetic,
shallow depth, soft ambient desk light, no brand logos, no watermarks.
```

### Clip C — any text box (`xtalk-demo-c-anywhere`)

```
Cinematic vertical montage, 9:16 fullscreen, no black bars. Quick cuts: code editor with a blinking
caret, then a browser search box, then an email compose window. In each, a floating black mic bar
activates and fresh text pastes at the caret. Fast premium SaaS ad pacing, photoreal Windows UI,
no third-party logos, no letterboxing.
```

### Clip D — BYOK + buy (`xtalk-demo-d-buy`)

```
Cinematic vertical end card, 9:16 fullscreen, no letterboxing. Glossy black setup wizard window:
Bring your own xAI API key. Then end frame: xTalk · Talk to your computer · £14.99 one-time,
launch £9.99 with code XTALKLAUNCH. Clean typography, dark premium tech look, soft particle glow,
no SpaceX branding, no fake store badges.
```

## Generate + stitch

```powershell
cd C:\Users\Vera-at-home\projects\vera-home
.\.venv\Scripts\python.exe scripts\social\xai_imagine.py video --youtube --duration 15 `
  --slug xtalk-demo-a-open --prompt "<Clip A prompt>"
# repeat B/C/D …

# Stitch (after all four exist):
$list = @"
file 'data/social/xai-imagine/xtalk-demo-a-open.mp4'
file 'data/social/xai-imagine/xtalk-demo-b-notepad.mp4'
file 'data/social/xai-imagine/xtalk-demo-c-anywhere.mp4'
file 'data/social/xai-imagine/xtalk-demo-d-buy.mp4'
"@
$list | Set-Content -Encoding ascii data\social\xai-imagine\xtalk-demo-concat.txt
ffmpeg -y -f concat -safe 0 -i data/social/xai-imagine/xtalk-demo-concat.txt `
  -c copy data/social/xai-imagine/xtalk-demo-60s.mp4
```

## YouTube Short description (paste)

```
Talk to your computer. xTalk — floating Windows dictation. Bring your own xAI key.
£14.99 · launch week £9.99
https://buy.stripe.com/fZu9ATcTI87PbK26Hmbo401

AI artist concept — UI dramatized. Not affiliated with xAI or SpaceX.
Netwrx Solutions Limited
```
