"""
Holy Bible · AI Assisted — backend.

A thin, secure proxy in front of the study companion's brain. The mobile
app never talks to a model directly; it calls this service.

Free first (Anthony's standing rule, 16 December 2026): the companion runs
on a free, open model by default, through any OpenAI-compatible endpoint
such as Ollama on the free Oracle server (the same Llama brain as Oluchi
Fire). The paid Claude API is used only if HOLYBIBLE_AI_PROVIDER is set to
"claude" on purpose. With no brain connected the endpoint answers 503 and
the app says gently that the guide is resting; Scripture and prayer never
depend on it.

Run locally:
    pip install -r requirements.txt
    export HOLYBIBLE_BRAIN_URL=http://localhost:11434/v1   # Ollama
    export HOLYBIBLE_BRAIN_MODEL=llama3.2:3b
    uvicorn app:app --reload --port 8000
"""
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Literal, Optional
from collections import deque
from time import time
import os
import re
import httpx
import jwt  # PyJWT — signs the short-lived voice-room tokens

app = FastAPI(title="Holy Bible · AI Assisted — Backend", version="0.2.0")

# Origins allowed to call this API: the public web preview and local dev.
# Native apps send no Origin header, so they are unaffected by CORS.
ALLOWED_ORIGINS = [
    o.strip()
    for o in os.environ.get(
        "HOLYBIBLE_ALLOWED_ORIGINS",
        "https://enricht16.github.io,http://localhost:8081,http://localhost:19006",
    ).split(",")
    if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# ── The study companion's brain ──────────────────────────────────────
# "free" (default): an open model behind an OpenAI-compatible endpoint,
#   for example Ollama on the free Oracle server. No key, no bill.
# "claude": the paid Claude API. Only when chosen on purpose.
AI_PROVIDER = os.environ.get("HOLYBIBLE_AI_PROVIDER", "free").strip().lower()
BRAIN_URL = os.environ.get("HOLYBIBLE_BRAIN_URL", "").rstrip("/")
BRAIN_MODEL = os.environ.get("HOLYBIBLE_BRAIN_MODEL", "llama3.2:3b")
# Optional: some free endpoints want a bearer token. Ollama does not.
BRAIN_TOKEN = os.environ.get("HOLYBIBLE_BRAIN_TOKEN", "")

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
CLAUDE_MODEL = os.environ.get("HOLYBIBLE_MODEL", "claude-sonnet-5")
MAX_TOKENS = int(os.environ.get("HOLYBIBLE_MAX_TOKENS", "600"))


def brain_ready() -> bool:
    if AI_PROVIDER == "claude":
        return bool(ANTHROPIC_API_KEY)
    return bool(BRAIN_URL)


def brain_model() -> str:
    return CLAUDE_MODEL if AI_PROVIDER == "claude" else BRAIN_MODEL


# Voice calls switch. Calls stay off until Anthony says so, even if
# LiveKit values are present, so nothing goes live by accident.
VOICE_CALLS_ENABLED = os.environ.get("HOLYBIBLE_VOICE_CALLS", "off").strip().lower() == "on"

# Subscription switch. The app is free forever; this exists only so the
# design in docs/SUBSCRIPTION-OPTION.md can never charge anyone by accident.
SUBSCRIPTION_ENABLED = False

# ── Voice calls (Phase 3 · Slice 2) ──────────────────────────────────
# The app's Prayer Circle calls travel over LiveKit. This service holds
# the LiveKit API secret and mints short-lived room tokens; the app
# never sees the secret, only a token for one room, for one person, for
# a couple of hours. Until the three LIVEKIT_* variables are set on the
# server, the endpoint answers 503 and the app says calls are not yet
# awake — nothing else breaks.
LIVEKIT_URL = os.environ.get("LIVEKIT_URL", "")
LIVEKIT_API_KEY = os.environ.get("LIVEKIT_API_KEY", "")
LIVEKIT_API_SECRET = os.environ.get("LIVEKIT_API_SECRET", "")

# Who is asking is proven by their Supabase session token, verified
# against Supabase Auth. Both of these values are public by design (the
# same pair ships inside the app); authority lives in the user's token.
SUPABASE_URL = os.environ.get(
    "HOLYBIBLE_SUPABASE_URL", "https://wrhwaghauinxtytyyrgm.supabase.co"
)
SUPABASE_ANON_KEY = os.environ.get(
    "HOLYBIBLE_SUPABASE_ANON_KEY",
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6IndyaHdhZ2hhdWlueHR5dHl5cmdtIiwicm9sZSI6ImFub24iLCJpYXQiOjE3ODUxNjU4NzUsImV4cCI6MjEwMDc0MTg3NX0.gqj36CZkpORrcGnQjlYP3mkN2uZaeUz0eSRAonWXBbY",
)

# ── Giving (Stripe) ──────────────────────────────────────────────────
# Donations run through Stripe Checkout: the app asks this server for a
# checkout link, the server creates the session with the secret key it
# alone holds, and the person pays on Stripe's own page. No card detail
# ever touches this service or the app. Until STRIPE_SECRET_KEY is set,
# the endpoint answers 503 and the Give page says so gently.
STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY", "")
STRIPE_CURRENCY = os.environ.get("HOLYBIBLE_STRIPE_CURRENCY", "gbp")
APP_URL = os.environ.get("HOLYBIBLE_APP_URL", "https://enricht16.github.io/holy-bible-ai")

SYSTEM_PROMPT = (
    "You are a warm, faithful study companion inside a Christian Bible app. "
    "You help readers understand Scripture with reverence, clarity, and humility. "
    "Draw on the historic Christian tradition and the plain sense of the text. "
    "Be concise (a few short paragraphs), pastoral, and encouraging. "
    "When a question touches contested doctrine between traditions, note the main "
    "views charitably rather than insisting on one. Never invent chapter-and-verse "
    "citations. You are an aid to study and prayer, not a replacement for Scripture, "
    "the Church, or a person's pastor."
)


# ── Gentle abuse guard ────────────────────────────────────────────────
# The endpoint can spend real compute, so each IP gets a fixed
# number of reflections per hour. In-memory is fine for one instance.
RATE_LIMIT_PER_HOUR = int(os.environ.get("HOLYBIBLE_RATE_LIMIT", "20"))
# Voice tokens are cheap to mint, so their bucket is roomier — enough
# for a family's evening of calls, still a wall against a script.
VOICE_RATE_LIMIT_PER_HOUR = int(os.environ.get("HOLYBIBLE_VOICE_RATE_LIMIT", "60"))
# Checkout links are cheap, but still not worth handing to a script.
DONATE_RATE_LIMIT_PER_HOUR = int(os.environ.get("HOLYBIBLE_DONATE_RATE_LIMIT", "30"))
_hits: dict[str, deque] = {}
_voice_hits: dict[str, deque] = {}
_donate_hits: dict[str, deque] = {}


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _within_rate_limit(ip: str, hits: dict[str, deque], limit: int) -> bool:
    now = time()
    if len(hits) > 10000:  # shed empty buckets under unusual load
        for k in [k for k, v in hits.items() if not v]:
            hits.pop(k, None)
    dq = hits.setdefault(ip, deque())
    while dq and now - dq[0] > 3600:
        dq.popleft()
    if len(dq) >= limit:
        return False
    dq.append(now)
    return True


class ExplainRequest(BaseModel):
    mode: Literal["explain", "ask"]
    reference: str
    passage: str
    question: Optional[str] = None


class ExplainResponse(BaseModel):
    answer: str
    reference: str
    model: str


@app.get("/api/health")
def health():
    return {
        "status": "online",
        "service": "holy-bible-backend",
        "provider": AI_PROVIDER,
        "model": brain_model(),
        "guide_configured": brain_ready(),
        "voice_configured": VOICE_CALLS_ENABLED and bool(LIVEKIT_URL and LIVEKIT_API_KEY and LIVEKIT_API_SECRET),
        "subscription_enabled": SUBSCRIPTION_ENABLED,
        "giving_configured": bool(STRIPE_SECRET_KEY),
    }


@app.post("/api/explain", response_model=ExplainResponse)
async def explain(req: ExplainRequest, request: Request):
    if not brain_ready():
        raise HTTPException(
            status_code=503,
            detail="The guide is resting just now. Scripture and prayer work as always.",
        )
    if not _within_rate_limit(_client_ip(request), _hits, RATE_LIMIT_PER_HOUR):
        raise HTTPException(
            status_code=429,
            detail="The guide needs a moment of rest — please try again in a little while.",
        )

    passage = req.passage.strip()[:6000]
    if req.mode == "ask":
        if not req.question or not req.question.strip():
            raise HTTPException(status_code=400, detail="A question is required in 'ask' mode.")
        user_msg = (
            f"Passage — {req.reference} (KJV):\n\n{passage}\n\n"
            f"A reader asks: {req.question.strip()}\n\n"
            "Answer their question in light of this passage and the wider witness of Scripture."
        )
    else:
        user_msg = (
            f"Passage — {req.reference} (KJV):\n\n{passage}\n\n"
            "Explain what this passage means: its context, its heart, and how a believer "
            "might carry it into daily life."
        )

    try:
        if AI_PROVIDER == "claude":
            answer = await _ask_claude(user_msg)
        else:
            answer = await _ask_free_brain(user_msg)
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Could not reach the guide just now.")
    except _BrainError as e:
        raise HTTPException(status_code=502, detail=f"Guide error ({e}).")

    answer = answer.strip() or "No reflection was returned. Please try again."
    return ExplainResponse(answer=answer, reference=req.reference, model=brain_model())


class _BrainError(Exception):
    pass


async def _ask_free_brain(user_msg: str) -> str:
    """Any OpenAI-compatible chat endpoint: Ollama, llama.cpp, vLLM."""
    payload = {
        "model": BRAIN_MODEL,
        "max_tokens": MAX_TOKENS,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ],
    }
    headers = {"content-type": "application/json"}
    if BRAIN_TOKEN:
        headers["authorization"] = f"Bearer {BRAIN_TOKEN}"
    async with httpx.AsyncClient(timeout=90.0) as client:
        r = await client.post(f"{BRAIN_URL}/chat/completions", json=payload, headers=headers)
    if r.status_code != 200:
        raise _BrainError(str(r.status_code))
    data = r.json()
    choices = data.get("choices") or []
    if not choices:
        return ""
    return str((choices[0].get("message") or {}).get("content", ""))


async def _ask_claude(user_msg: str) -> str:
    payload = {
        "model": CLAUDE_MODEL,
        "max_tokens": MAX_TOKENS,
        "system": SYSTEM_PROMPT,
        "messages": [{"role": "user", "content": user_msg}],
    }
    headers = {
        "x-api-key": ANTHROPIC_API_KEY,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    async with httpx.AsyncClient(timeout=45.0) as client:
        r = await client.post(ANTHROPIC_URL, json=payload, headers=headers)
    if r.status_code != 200:
        raise _BrainError(str(r.status_code))
    data = r.json()
    parts = [b.get("text", "") for b in data.get("content", []) if b.get("type") == "text"]
    return "\n".join(parts)


# ── Voice-room tokens ─────────────────────────────────────────────────

class CallTokenRequest(BaseModel):
    # The call's uuid, which doubles as the LiveKit room name. Room ids
    # are minted by the database and shared only with the call's own
    # participants (Row Level Security keeps them there), so holding a
    # valid room id is itself the proof of an invitation.
    room: str
    display_name: Optional[str] = None


class CallTokenResponse(BaseModel):
    token: str
    url: str


_ROOM_SHAPE = re.compile(r"^[0-9a-fA-F-]{16,64}$")


@app.post("/api/call-token", response_model=CallTokenResponse)
async def call_token(req: CallTokenRequest, request: Request):
    if not (VOICE_CALLS_ENABLED and LIVEKIT_URL and LIVEKIT_API_KEY and LIVEKIT_API_SECRET):
        raise HTTPException(
            status_code=503,
            detail="The calling service is not configured on the server yet.",
        )
    if not _within_rate_limit(_client_ip(request), _voice_hits, VOICE_RATE_LIMIT_PER_HOUR):
        raise HTTPException(
            status_code=429,
            detail="Too many calls just now — please try again in a little while.",
        )

    room = req.room.strip()
    if not _ROOM_SHAPE.match(room):
        raise HTTPException(status_code=400, detail="That is not a call id.")

    auth_header = request.headers.get("authorization", "")
    if not auth_header.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Please sign in first.")
    supabase_token = auth_header[7:].strip()

    # Ask Supabase who this token belongs to; a stale or forged token is
    # turned away here, before any room token exists.
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.get(
                f"{SUPABASE_URL}/auth/v1/user",
                headers={
                    "apikey": SUPABASE_ANON_KEY,
                    "Authorization": f"Bearer {supabase_token}",
                },
            )
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Could not verify the sign-in just now.")
    if r.status_code != 200:
        raise HTTPException(status_code=401, detail="Please sign in again.")

    user = r.json()
    identity = str(user.get("id", "")).strip()
    if not identity:
        raise HTTPException(status_code=401, detail="Please sign in again.")

    name = (req.display_name or "").strip()[:60] or "A friend in Christ"
    now = int(time())
    claims = {
        "iss": LIVEKIT_API_KEY,
        "sub": identity,
        "jti": identity,
        "nbf": now - 10,
        "exp": now + 2 * 3600,
        "name": name,
        "video": {
            "room": room,
            "roomJoin": True,
            "canPublish": True,
            "canSubscribe": True,
            "canPublishData": True,
        },
    }
    token = jwt.encode(claims, LIVEKIT_API_SECRET, algorithm="HS256")
    return CallTokenResponse(token=token, url=LIVEKIT_URL)


# ── Giving ────────────────────────────────────────────────────────────

class DonateRequest(BaseModel):
    amount_pounds: int
    frequency: Literal["once", "monthly"]
    gift_aid: bool = False


class DonateResponse(BaseModel):
    url: str


@app.post("/api/donate", response_model=DonateResponse)
async def donate(req: DonateRequest, request: Request):
    if not STRIPE_SECRET_KEY:
        raise HTTPException(
            status_code=503,
            detail="Giving is not configured on the server yet.",
        )
    if not _within_rate_limit(_client_ip(request), _donate_hits, DONATE_RATE_LIMIT_PER_HOUR):
        raise HTTPException(
            status_code=429,
            detail="A moment, please — try again shortly.",
        )
    if req.amount_pounds < 1 or req.amount_pounds > 5000:
        raise HTTPException(status_code=400, detail="Choose an amount between 1 and 5000 pounds.")

    pence = req.amount_pounds * 100
    monthly = req.frequency == "monthly"
    form: dict[str, str] = {
        "mode": "subscription" if monthly else "payment",
        "line_items[0][quantity]": "1",
        "line_items[0][price_data][currency]": STRIPE_CURRENCY,
        "line_items[0][price_data][unit_amount]": str(pence),
        "line_items[0][price_data][product_data][name]": (
            "Monthly gift to Holy Bible · AI Assisted" if monthly
            else "Gift to Holy Bible · AI Assisted"
        ),
        "success_url": f"{APP_URL}/give?thanks=1",
        "cancel_url": f"{APP_URL}/give",
        "metadata[gift_aid]": "yes" if req.gift_aid else "no",
        "metadata[app]": "holy-bible-ai",
    }
    if monthly:
        form["line_items[0][price_data][recurring][interval]"] = "month"
    else:
        form["submit_type"] = "donate"

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            r = await client.post(
                "https://api.stripe.com/v1/checkout/sessions",
                data=form,
                auth=(STRIPE_SECRET_KEY, ""),
            )
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="The giving service could not be reached just now.")

    if r.status_code != 200:
        raise HTTPException(status_code=502, detail=f"The giving service answered strangely ({r.status_code}).")

    url = r.json().get("url", "")
    if not url:
        raise HTTPException(status_code=502, detail="The giving service returned no checkout page.")
    return DonateResponse(url=url)


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("app:app", host="0.0.0.0", port=port, reload=False)
