# HookRelay

**Webhook delivery and event monitor with AI failure diagnosis.** HookRelay sits between a webhook sender (GitHub, Stripe, any service) and your application: it stores every event durably, delivers it with automatic retries, lets you replay it, and explains in plain English why a delivery failed.

Live demo: https://hookrelay-he82.onrender.com · API docs: https://hookrelay-he82.onrender.com/api/docs/

---

## Why it exists

Webhooks are one fragile HTTP call. If your server is down or errors, the event can be lost, failures are noticed late, and debugging means digging through logs. HookRelay adds what every integration needs and nobody wants to rebuild: durable storage, retries, an event log, replay, signature verification and diagnosis.

## Features

1. **Secure capture and logging.** Every endpoint gets a unique URL. Requests are verified (GitHub, Stripe and generic HMAC), de-duplicated, and stored with their exact bytes before the sender receives a success response. Forged requests are recorded as rejected without keeping their payload.
2. **Reliable delivery, retries and replay.** A background worker forwards each event, records every attempt, retries temporary failures with exponential backoff and jitter, fails permanent ones immediately, and supports manual replay.
3. **Monitoring dashboard with AI diagnosis.** Live metrics, searchable event history, attempt timelines and a structured explanation of each failure (what happened, likely cause, evidence, steps, confidence).

## Screens

### Project overview — KPIs and 24-hour activity chart

![Project overview](docs/screenshots/01-overview.png)

### Event feed — searchable, filterable, with live status

![Event feed](docs/screenshots/02-events.png)

### Event detail — attempt timeline and AI diagnosis panel

![Event detail with diagnosis](docs/screenshots/03-event-detail-diagnosis.png)

### Endpoint setup — receive URL, verification, destination

![Endpoint setup](docs/screenshots/04-endpoint-setup.png)

## How it works

### Architecture

![HookRelay architecture](docs/screenshots/architecture.png)

See `docs/blueprint.md` for the full design. The diagram shows: webhook senders and the browser hit Render's HTTPS edge; a single Render container runs Django/DRF, a Celery worker and Celery beat; Neon PostgreSQL is the system of record; Upstash Redis carries the wake-up messages between Django and the worker.

### Event lifecycle

![Event state machine](docs/screenshots/event-lifecycle.png)

States: `pending → in_progress → delivered`, or `in_progress → retrying → in_progress`, or `in_progress → failed`. Replay moves a failed or delivered event back to `pending`.

### Data model (ERD)

![HookRelay ERD](docs/screenshots/erd.png)

Eight tables: users, projects, endpoints, events, delivery_attempts, ai_diagnoses, audit_logs, feedback_entries. Full schema in `docs/prd.md` §4.

**Design decisions worth knowing**

- **PostgreSQL is the source of truth and the scheduler.** Retries are stored as `next_attempt_at` and claimed with `SELECT ... FOR UPDATE SKIP LOCKED`; Redis is only a doorbell. If Redis or a worker dies, nothing is lost and the sweeper recovers.
- **Raw bytes are stored and forwarded unchanged**, and every delivery is re-signed (`X-HookRelay-Signature`) because provider signatures such as Stripe's expire.
- **At-least-once delivery.** Every attempt carries the same `X-HookRelay-Event-Id` so receivers can de-duplicate. HookRelay does not promise exactly-once delivery or ordering.

## Security

SSRF protection (public-IP-only destinations, re-checked at send time, connection pinned to the validated IP, redirects never followed) · HMAC verification with constant-time comparison · secrets encrypted at rest and shown once · owner-scoped queries with 404 for foreign ids · access token in memory plus rotating httpOnly refresh cookie · rate limits · request size limits · strict security headers and CSP · redaction before anything is stored or sent to an AI provider · untrusted text treated as data by the AI layer, with validated output and a rule-based fallback. Evidence for each claim: [docs/security-review.md](docs/security-review.md).

## Tech stack

Python 3.12, Django 5.2 LTS, Django REST Framework, SimpleJWT, PostgreSQL 16, Redis 7, Celery, httpx · React, Vite, Tailwind CSS v4, React Router, TanStack Query, react-hook-form, Recharts · Docker, Render, Neon, Upstash · pytest, Vitest, Testing Library, MSW.

## Run it locally (Windows PowerShell)

```powershell
git clone https://github.com/HexEnigma/Hookrelay.git hookrelay ; cd hookrelay
copy .env.example .env          # fill DJANGO_SECRET_KEY and FIELD_ENCRYPTION_KEY
docker compose up -d            # PostgreSQL on 5433, Redis on 6379

cd backend
python -m venv .venv ; .\.venv\Scripts\Activate.ps1
pip install -r requirements\dev.txt
python manage.py migrate
python manage.py runserver
# second window:  celery -A config worker --pool=solo --loglevel=info   (Windows)
# third window:   celery -A config beat --loglevel=info

cd ..\frontend
npm install
copy .env.example .env.local    # set VITE_MOCK_EVENTS=false for real data
npm run dev                     # http://localhost:5173
```

Generate secrets:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(50))"
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

## Tests

```powershell
cd backend  ; pytest           # 258 tests
cd frontend ; npm test         # 42 tests
```

CI runs both plus a Docker build on every push. Production smoke test:

```powershell
python tools\smoke_test.py https://hookrelay-he82.onrender.com --with-retry
```

## Deploy

One Render Web Service (Docker runtime, **Singapore**) runs the whole app in one container: gunicorn serves the API and the built React SPA; Celery worker and Celery beat run alongside in the same container via `start.sh`. Two managed services back it:

- **Neon** (PostgreSQL 16) — system of record. Pooled connection string is `DATABASE_URL`.
- **Upstash** (Redis 7, TLS) — Celery broker and shared rate-limit cache. `rediss://` URL is `REDIS_URL`.

Environment variables are set in Render's dashboard. On each boot, `start.sh` runs migrations, spawns the worker and beat, then serves gunicorn on `$PORT`.

### Local rehearsal (Docker Compose)

The same Dockerfile builds locally. For a full stack on your PC (Caddy + Postgres + Redis + web + worker + beat), see `docker-compose.prod.yml`. Copy `.env.prod.example` to `.env.prod`, fill it, then `docker compose -p hookrelay-prod --env-file .env.prod -f docker-compose.prod.yml up -d --build`.

## Project structure

```text
backend/apps/  core accounts projects events ingestion delivery diagnosis audit feedback
frontend/src/  api components context hooks layouts lib pages test
tools/         receiver.py send_webhook.py load_test.py smoke_test.py
docs/          prd.md blueprint.md api-contract.md ui-spec.md
               security-review.md presentation-script.md defense-qa.md
               user-validation.md final-checklist.md business-guide.md screenshots/
```

## Known limitations

Delivery is at-least-once and unordered · one destination per endpoint · no email verification or password reset · no network-level egress firewall beyond the IP checks · the Stripe verifier is tested against the documented scheme, not a live Stripe account · AI explanations are hypotheses, and the product works fully with rule-based explanations only · **free tier runs on Render's smallest plan**, so the service sleeps after 15 min idle (first request after idle takes ~30–60 s to wake), Celery beat's schedule is in `/tmp` (rebuilt on wake), and the whole stack fits inside 0.1 CPU — fine for evaluation, not a throughput benchmark.

## Real-user validation

Three testers with different experience levels (Beginner, Intermediate, Advanced) completed the five-minute tour on the live URL without coaching. Average diagnosis usefulness: **3.7/5**. All three said HookRelay would likely save them debugging time. Common themes: "what is an endpoint?" clarity, visibility of the retry schedule, and wanting the diagnosis panel to surface the raw HTTP status more prominently. Full notes: [docs/user-validation.md](docs/user-validation.md).

## Getting started for business owners

Plain-English tour, no code required: [docs/business-guide.md](docs/business-guide.md).