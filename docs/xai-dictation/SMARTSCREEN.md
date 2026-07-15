# Windows SmartScreen — xTalk Setup

## Root cause (current unsigned builds)

`xTalk-Setup.exe` is **not Authenticode-signed**. Windows Defender SmartScreen treats it as an **unrecognised app** with **Publisher: Unknown publisher**. New reputation (few downloads) makes the blue/yellow block more likely even after you buy a cert — signing replaces “Unknown publisher” with **Netwrx Solutions Limited**; reputation still builds with clean downloads over time.

This is **not** a virus finding and **not** Netwrx affiliation with Microsoft. It is reputation + signature policy.

## Immediate bypass (your PC / test buyers)

Safe for files you built or downloaded from your own Stripe/Gumroad flow:

1. Double-click `xTalk-Setup.exe`.
2. When **Windows protected your PC** appears, click **More info**.
3. Confirm Application = `xTalk-Setup.exe`, Publisher = **Unknown publisher** (until signed).
4. Click **Run anyway**.
5. Finish the Inno wizard (user-folder install, no admin).

Buyers on unsigned v1 will see the same steps until Netwrx ships signed builds.

## Buyer FAQ (paste into listings)

**Windows says “Windows protected your PC”?**  
That is SmartScreen for a new or unsigned installer. Click **More info**, then **Run anyway**. The app installs under your user folder (`%LocalAppData%\xTalk`) and does not need Administrator. After we ship code-signed builds, the publisher name will show as Netwrx Solutions Limited.

## Publisher signing checklist (Netwrx)

| Step | Action |
|------|--------|
| 1 | Buy an **OV** (Organization Validation) code signing cert for **Netwrx Solutions Limited** (UK Ltd). |
| 2 | Complete CA identity checks (Companies House / docs). Private key must live on **USB token / HSM / cloud HSM** (CA/B Forum rule since 2023). |
| 3 | Install Windows SDK (**signtool.exe**) on the build PC. |
| 4 | Set env vars (User or CI secrets — never commit passwords): see below. |
| 5 | Rebuild: `.\scripts\build_xai_dictation.ps1` — signs `xtalk.exe` + Inno `xTalk-Setup.exe` when vars are set. |
| 6 | Verify: right-click Setup → Properties → Digital Signatures → Netwrx… |
| 7 | Ship the **same** signed binary via Stripe/Gumroad/GitHub Release; keep file hash stable per version. |
| 8 | Reputation: clean downloads over days/weeks reduce SmartScreen friction. **EV** can help identity strength but is **not** required for a £15 indie app; since ~2024 Microsoft builds SmartScreen reputation mainly from download history for both OV and EV. |

### Practical recommendation (indie ~£15 app)

- **Start with OV**, not EV — lower cost/validation friction; enough to show **Netwrx Solutions Limited** instead of Unknown publisher.
- Sensible UK/small-company vendors (compare current quotes; prices move): **SSL.com** (often cheapest OV + cloud eSigner), **Sectigo**, **DigiCert** (premium). Expect roughly **low–mid hundreds USD/GBP per year** plus token/HSM or cloud-signing fees — not a free Microsoft feature.
- Skip EV until volume or enterprise buyers demand it (EV is still required for **kernel-mode drivers**, which xTalk is not).
- Do **not** buy a cert until soft-launch sales justify it; unsigned + honest FAQ is fine for early testers.

### Build env (optional — skip = unsigned)

```text
XTALK_SIGN_SUBJECT=Netwrx Solutions Limited
# or:
# XTALK_SIGN_CERT_THUMBPRINT=<sha1 from certmgr>
# XTALK_SIGN_PFX=C:\secure\netwrx-codesign.pfx
# XTALK_SIGN_PFX_PASSWORD=...
# XTALK_SIGNTOOL=C:\Path\to\signtool.exe
# XTALK_SIGN_TIMESTAMP_URL=http://timestamp.digicert.com
```

Force unsigned: `.\scripts\build_xai_dictation.ps1 -SkipSign`

### Agent memory

- **Unsigned** → SmartScreen “Unknown publisher” → buyers use More info → Run anyway.
- **Signed OV** + repeated clean downloads → publisher name + reputation builds.
- **EV** → stronger validation / historically less SmartScreen friction; not the cheapest first step for xTalk.

## Related

- Build: `scripts/build_xai_dictation.ps1`
- Inno: `tools/xai-dictation/packaging/xai-dictation.iss` (`SignTool=xtalksign` when `/DSIGNING`)
- Sell: `docs/xai-dictation/SELL-AND-PUBLISH.md`
- Runbook: `docs/xai-dictation/listing/XTALK_STRIPE_RUNBOOK.md`
