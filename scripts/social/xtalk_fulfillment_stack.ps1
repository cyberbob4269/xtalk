# Start xTalk live fulfillment stack (PC must stay awake)
# 1) webhook :8787  2) Cloudflare quick tunnel  3) stripe listen --live
# After tunnel URL prints, sync it and re-point Payment Links:
#   python scripts/social/sync_stripe_env.py --set XTALK_PUBLIC_BASE_URL=https://....trycloudflare.com
#   python scripts/social/stripe_fulfill_xtalk.py --configure-links

$ErrorActionPreference = "Stop"
$Root = "C:\Users\Vera-at-home\projects\vera-home"
Set-Location $Root
$py = Join-Path $Root ".venv\Scripts\python.exe"
$stripe = Join-Path $env:LOCALAPPDATA "stripe-cli\stripe.exe"
$cloudflared = Join-Path $env:LOCALAPPDATA "cloudflared\cloudflared.exe"

if (-not (Test-Path $stripe)) { throw "Stripe CLI missing at $stripe" }
if (-not (Test-Path $cloudflared)) { throw "cloudflared missing at $cloudflared" }

Write-Host "Starting webhook server..."
$server = Start-Process -PassThru -WindowStyle Minimized -FilePath $py -ArgumentList @(
  "scripts\social\stripe_xtalk_webhook_server.py", "--port", "8787"
)
Start-Sleep 2

Write-Host "Starting Cloudflare quick tunnel (copy the https://....trycloudflare.com URL)..."
$tunnel = Start-Process -PassThru -NoNewWindow -FilePath $cloudflared -ArgumentList @(
  "tunnel", "--url", "http://127.0.0.1:8787", "--no-autoupdate"
)

Write-Host "Starting stripe listen --live ..."
try {
  & $stripe listen --live --forward-to "localhost:8787/api/stripe/webhook" `
    --events "checkout.session.completed,checkout.session.async_payment_succeeded"
}
finally {
  if ($tunnel -and -not $tunnel.HasExited) { Stop-Process -Id $tunnel.Id -Force -ErrorAction SilentlyContinue }
  if ($server -and -not $server.HasExited) { Stop-Process -Id $server.Id -Force -ErrorAction SilentlyContinue }
}
