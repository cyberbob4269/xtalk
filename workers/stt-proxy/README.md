# xTalk STT proxy (Cloudflare Worker)

Forwards `POST /v1/stt` to `https://api.x.ai/v1/stt`, injecting `Authorization: Bearer …` from a Worker secret. The xTalk Windows client calls this when the buyer has **no** `XAI_API_KEY` in Windows User env.

## Prerequisites

- [Cloudflare account](https://dash.cloudflare.com/) with Workers enabled
- [Node.js](https://nodejs.org/) 18+ and npm
- An xAI API key (stored only as a Worker secret — never in this repo or the client)

## Deploy

```bash
cd workers/stt-proxy
npm install
npx wrangler login
npx wrangler secret put XAI_API_KEY   # paste key at prompt — not saved to disk
npx wrangler deploy
```

## Custom domain (recommended)

1. In Cloudflare DNS, add a proxied CNAME (e.g. `stt` → your `*.workers.dev` hostname) or attach a route in `wrangler.toml`.
2. Set the client default in `src/stt_routing.py` (`DEFAULT_STT_PROXY_BASE`) or override per machine with Windows User env `XTALK_STT_PROXY_URL`.

Example route block in `wrangler.toml`:

```toml
routes = [{ pattern = "stt.netwrxsolutions.com/*", zone_name = "netwrxsolutions.com" }]
```

## Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/health` | Liveness check |
| `POST` | `/v1/stt` | Multipart audio upload (same body shape as xAI STT) |

## Rate limiting

The worker enforces a per-IP counter (default **30 requests/minute**) inside each isolate. For production, also add [Cloudflare Rate Limiting](https://developers.cloudflare.com/waf/rate-limiting-rules/) on the route.

## Security notes

- Client requests must **not** include `Authorization`; the worker overwrites upstream auth.
- The worker never returns `XAI_API_KEY` in responses or error bodies.
- Do not log request bodies (audio) in production.

## Local dev

```bash
npx wrangler dev
# In another terminal, with a dev secret in .dev.vars (gitignored):
echo 'XAI_API_KEY=xai-your-dev-key' > .dev.vars
```

Point the client at the dev URL via `XTALK_STT_PROXY_URL=http://127.0.0.1:8787` (User env or process env).
