# xTalk — free acquisition strategy (target: first 10 sales)

**Product:** Talk to Your Computer (xTalk) · **£9.99 / $9.99 launch** · **£14.99 / $12.99 full**  
**Buy UK launch:** https://buy.stripe.com/fZu9ATcTI87PbK26Hmbo401  
**Buy UK full:** https://buy.stripe.com/8x26oHg5U0Fn6pI8Pubo400  
**Buy US $9.99:** https://buy.stripe.com/8x26oHg5U5ZH4hAfdSbo402  
**Buyer installer:** https://github.com/cyberbob4269/xtalk/releases/download/v1.0.3/xTalk-Setup.exe

Honest pitch: floating Windows dictation · speech included · one-time pay · not affiliated with xAI/SpaceX.

**Skills (agents):** `xtalk-ads-social` · `xtalk-stripe-sales`  
**Ad queue:** `data/social/xtalk-ads/POSTING_QUEUE.md`

---

## Priority order (what actually converts)

| Rank | Channel | Why | Effort |
|------|---------|-----|--------|
| 1 | **YouTube Short** (demo already rendered) | Search + browse; demo is the product | Medium |
| 2 | **X / Twitter** (@LSST_LAB or personal) | Fast feedback; link in post | Low |
| 3 | **Accessibility / disability Twitter + forums** | Dictation = real need | Medium |
| 4 | **Indie Hackers / micro-SaaS threads** | Buyers expect a working install, not homework | Low |
| 5 | **Reddit (value-first, not spam)** | High reach if honest | Medium |
| 6 | **Discord / Slack communities** | Warm audiences | Medium |
| 7 | **Product Hunt** | After 1–2 happy buyers + FAQ | Later |
| 8 | **itch.io** | Gamers/creators browse tools | Low |
| 9 | **Cold LinkedIn** | Weak for £10 utilities | Skip early |
| 10 | **Paid ads** | Only after funnel proven | Later |

Do **not** buy fake reviews or spam Discord “promo” channels. Platforms ban that; refunds spike.

---

## Week-1 plan to 10 sales (free)

### Day 0 — funnel live (required)
- [x] Stripe Payment Link + webhook + public download thanks page
- [x] Static installer URL (GitHub Release) + Range/streaming download
- [x] US $9.99 + UK £9.99 payment links
- [ ] One clean test checkout → full Setup download from GitHub Release
- [ ] Pin buy link in bio / tools page

### Day 1+ — owned channels (in progress)
- [x] X: ISS funny landscape — https://x.com/i/web/status/2076525008977895818
- [x] YT landscape ISS — https://www.youtube.com/watch?v=LkCOrte2RDo
- [x] YT Short ad-3 mobile 9:16 — https://www.youtube.com/watch?v=COwfPrGJud0
- [x] YT Short ISS remake 9:16 — https://www.youtube.com/watch?v=QCNv0ne-Omc
- [ ] Continue spaced queue (`xtalk-ad-1`, UK ad-2) — see `POSTING_QUEUE.md`
- [ ] True product demo Short (mic → text in Notepad/Cursor) if not already live

### Days 2–4 — communities (copy/paste, one post each, no cross-spam)

**Best free rooms / boards (participate first; soft-sell last):**

| Place | How to show up |
|-------|----------------|
| r/Accessibility | “I built a floating dictation bar for Windows for people who type less — speech included, no subscription. Feedback?” |
| r/speechtech / r/LocalLLaMA-adjacent | Only if framing is a real Windows tool, not “AI hype” |
| r/Windows11 | Demo GIF + “one-time £9.99 launch” — follow self-promo rules |
| r/SideProject / r/indiehackers | Launch story: PyInstaller + Stripe fulfillment lessons |
| Indie Hackers “Milestone” | “Shipped Windows dictation with included speech — looking for 10 paying users” |
| Discord: indie hacker / maker servers | Share in `#shipping` / `#feedback`, not `#ads` |
| X lists: accessibility advocates, Windows power users | Reply helpfully; link only when asked or in one launch thread |
| Hacker News “Show HN” | Only with technical write-up (Inno + Stripe webhook), not a naked link |

**Skip / high-ban risk:** random Facebook groups, Telegram “crypto” rooms, mass DM, Product Hunt on day 1, buying upvotes.

### Days 5–7 — double down on winners
- If Short gets CTR → post 2 variants (Notepad focus / Cursor focus)
- If Reddit thread dies → don’t re-spam; open a new angle (accessibility story)
- Offer **launch week £9.99** only; expire mentally after 10 sales or 7 days

---

## Message formulas (steal these)

**One-liner:** Talk to your computer.

**Tweet:**
```
Talk to your computer.

xTalk = floating Windows mic → text lands in any focused box.
Speech included — no API key needed. One-time buy.

Launch: £9.99
https://buy.stripe.com/fZu9ATcTI87PbK26Hmbo401
```

**Reddit / IH (soft):**
```
Built a small Windows app: click a floating mic, speak, text pastes where your cursor is.
Speech is included (optional own xAI key in settings). One-time Stripe checkout.
Looking for harsh feedback from people who dictate a lot — happy to answer install/SmartScreen questions.
Launch link in comments if allowed.
```

---

## Metrics for “10 sales”

Track in `data/social/xtalk_sales.jsonl` (webhook already logs):

| # | Date | Channel that sent them | Notes |
|---|------|------------------------|-------|
| 1–10 | … | YT / X / Reddit / … | |

Stop guessing after 10: keep the top 2 channels, cut the rest.

---

## Ops while selling

Buyer downloads are served from the **GitHub Release** (`XTALK_STATIC_DOWNLOAD_URL`). Stripe success redirects should point there — not at ephemeral Cloudflare quick tunnels.

For local webhook dev, `xtalk_fulfillment_stack.ps1` can run the server plus `stripe listen`. Tunnel URLs change when restarted; never wire those into Payment Link success URLs for real buyers.

---

## Ethics (non-negotiable)

- Speech is included with the app; optional BYOK bills xAI on the buyer’s own account  
- No SpaceX / xAI affiliation claims  
- No fake scarcity beyond real launch week
