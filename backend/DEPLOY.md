# Deploying the study companion backend (free first)

Anthony's standing rules, 15 and 16 December 2026: no DigitalOcean for
now, free hosting first, and every app encrypted before it goes on any
server. Nothing here is switched on until Anthony says yes.

The backend is a small FastAPI service. It answers the app's Explain and
Ask requests using a free, open model, and it holds any secret values so
the app never does.

## Where it runs (free)

Render's free web service is the plan: Source Directory `backend/`, run
command `uvicorn app:app --host 0.0.0.0 --port $PORT`. Render's free
service sleeps when idle, so the first reflection after a quiet spell
takes up to a minute; Scripture and prayer are unaffected because they
never touch the server. All traffic is HTTPS.

## The brain (free)

The study companion talks to any OpenAI-compatible endpoint. The plan is
the same free Llama brain as Oluchi Fire: Ollama on the Oracle Always Free
server, model `llama3.2:3b`, reached over HTTPS through a Cloudflare
Tunnel.

| Key | Value | Notes |
|---|---|---|
| `HOLYBIBLE_AI_PROVIDER` | `free` | the default; `claude` is paid and needs Anthony's yes |
| `HOLYBIBLE_BRAIN_URL` | `https://<tunnel>/v1` | the Ollama endpoint |
| `HOLYBIBLE_BRAIN_MODEL` | `llama3.2:3b` | |
| `HOLYBIBLE_BRAIN_TOKEN` | optional | only if the tunnel is protected by a token; mark as secret |
| `HOLYBIBLE_RATE_LIMIT` | `20` | reflections per hour per visitor |

With no brain set, `/api/health` shows `"guide_configured": false` and the
app says the guide is resting. Nothing else breaks.

## Encryption and privacy

The backend stores nothing: no passages, no questions, no accounts. The
Prayer Circle lives in Supabase, which encrypts its disks at rest, but
Supabase holds those keys, so it does not meet the "keys the server
company does not hold" rule in full. Prayer intentions should be
encrypted on the phone before upload before the Circle is opened to the
public; that is recorded as an open item in docs/PHASE-3-STATUS.md.

## Waking the voice calls (Phase 3 · Slice 2)

The Prayer Circle's voice calls travel over LiveKit, which is open source
(Apache 2.0). Calls stay off until `HOLYBIBLE_VOICE_CALLS=on` is set,
even when the LiveKit values are present. See docs/VOICE-CALLS-FREE.md for
the free self-hosted route on the Oracle server, which needs no account
with LiveKit at all. The steps below are the alternative, LiveKit Cloud's
free plan, which needs an account and so needs Anthony's yes first.

1. Create a free account at **cloud.livekit.io** and make a project
   (call it anything — "Holy Bible" is fine).
2. In the LiveKit project: **Settings → Keys → Create key**. It shows a
   websocket URL (`wss://…livekit.cloud`), an API key, and an API
   secret.
3. On the backend service, add these environment variables and redeploy
   (plus `HOLYBIBLE_VOICE_CALLS` = `on`):
   | Key | Value | Notes |
   |---|---|---|
   | `LIVEKIT_URL` | `wss://…livekit.cloud` | the project's URL |
   | `LIVEKIT_API_KEY` | `API…` | |
   | `LIVEKIT_API_SECRET` | `…` | tick **Encrypt** |
4. **Check it:** `<your-url>/api/health` should now say
   `"voice_configured": true` — and calls ring from the app at once,
   with no new deploy of the app itself.

The API secret never leaves the server: the app asks this service for a
short-lived room token (proving who it is with its Supabase sign-in),
and that token opens exactly one room for a couple of hours.

## Waking the giving (Stripe donations)

Donations run through Stripe Checkout: the app asks this backend for a
checkout link and the person pays on Stripe's own page, so no card ever
touches the app or this server. Until the key is set, the Give page
says gently that giving is nearly ready.

1. In the Stripe dashboard: **Developers → API keys** — copy the
   **Secret key** (`sk_live_…`, or `sk_test_…` to try it first).
2. On the backend service, add the environment variable
   `STRIPE_SECRET_KEY` with that value — tick **Encrypt** — and
   redeploy.
3. **Check it:** `<your-url>/api/health` should say
   `"giving_configured": true`, and the Give page's button then opens
   Stripe Checkout. One-time gifts use a donate button; monthly gifts
   create a subscription the giver can cancel from Stripe's receipts.

Optional: `HOLYBIBLE_STRIPE_CURRENCY` (default `gbp`) and
`HOLYBIBLE_APP_URL` (where Stripe returns the giver afterwards).

## Notes

- CORS is locked to `https://enricht16.github.io` and local dev by
  default; set `HOLYBIBLE_ALLOWED_ORIGINS` (comma-separated) when the
  app gets its own domain.
- The per-IP rate limit protects your Anthropic credit from abuse.
- `.do/app.yaml` in the repo root mirrors this configuration.
