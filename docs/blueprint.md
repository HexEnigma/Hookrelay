# HookRelay — Design Blueprint

**Author:** Hamim Shahriar · **Course:** Full Stack Capstone Sprint · **Version:** 1.0

**Live demo:** https://hookrelay-he82.onrender.com · **API docs:** https://hookrelay-he82.onrender.com/api/docs/

Consolidates the four design deliverables produced in waterfall Phases 2–4: PRD, Architecture Blueprint, API Contract v1, and UI/UX Spec. Sections are continuous; duplicates are merged. The deployment described in §8 reflects the final Render + Neon + Upstash stack — earlier planning documents referenced a Docker Compose + Oracle VM route that was superseded at Phase 10 (see `README.md` for deployment detail).

---

## 1. Product Requirements

### 1.1 Pitch

**HookRelay: Webhook Delivery and Event Monitor with AI Diagnosis.** A reliable middleman for webhooks: it captures events from GitHub, Stripe, or any sender, stores them durably, delivers them with automatic retries, and explains in plain English why a delivery failed.

### 1.2 The problem

Webhooks are one fragile HTTP call. When the receiving server is down, slow, or misconfigured, events are lost or mishandled, failures are noticed late, and debugging means reading logs and guessing. Specifically:

1. **Lost events.** Senders retry on their own schedule or not at all (GitHub does not retry).
2. **Invisible failures.** Noticed late, if ever.
3. **No replay.** No simple way to resend the exact original event after fixing a bug.
4. **Unverified and duplicate events.** Forged or repeated requests corrupt state.
5. **Slow diagnosis.** A 401, a timeout, or a connection refusal takes time to interpret in context.

HookRelay sits between sender and application: capture, verify, store, deliver, retry, monitor, diagnose, replay. It promises **at-least-once** delivery with full history. It does not claim exactly-once delivery or that events can never be lost.

### 1.3 Who uses it, and when

Developers, freelancers, students, and small teams integrating webhook senders. They reach for HookRelay when a webhook "didn't arrive", when the app was down during an event, or when they want to see exactly what a provider sent. Senders like Pathao, Stripe, or GitHub have their own infrastructure — they don't use this. The merchants and developers on the receiving end do.

### 1.4 Core features

**Feature 1 — Secure Event Capture and Logging**

- **F1-1:** Users create a project and an endpoint; the endpoint gets a `/hooks/<receive_token>/` URL with an unguessable token (≥ 32 chars).
- **F1-2:** A valid signed POST (GitHub `X-Hub-Signature-256` or generic HMAC) is stored with raw body, allow-listed headers, verified status, before 202 is returned.
- **F1-3:** An invalid signature returns 401, appears as rejected in the event list, and its body is not stored.
- **F1-4:** A request to a `none`-mode endpoint is stored and labelled unverified.
- **F1-5:** A second request with the same provider event id for the same endpoint returns 200 and creates no new event.
- **F1-6:** Body over 256 KB returns 413; malformed returns 400; unknown token returns 404.
- **F1-7:** `Authorization`, `Cookie`, and API-key headers are never stored. Secrets are encrypted and shown once.
- **F1-8:** A user can never read or modify another user's resources (always 404).

**Feature 2 — Reliable Delivery, Automatic Retries, Replay**

- **F2-1:** A stored event is delivered by a background worker with original body bytes and HookRelay headers (stable event id, attempt number, timestamp, HMAC signature).
- **F2-2:** Every attempt records status code, outcome, duration, redacted response snippet, and error message.
- **F2-3:** Connection errors, timeouts, 408, 425, 429, and 5xx (except 501, 505) retry with exponential backoff and jitter up to the endpoint's `max_attempts`; `Retry-After` honoured up to 1 hour.
- **F2-4:** Other 4xx, redirects, and blocked destinations fail without retry.
- **F2-5:** Exhausted or non-retryable failures become `failed`.
- **F2-6:** Replay schedules exactly one new delivery; concurrent or repeated clicks never duplicate jobs.
- **F2-7:** If the queue is down at ingestion, the event still delivers within ~30 s via the sweeper.
- **F2-8:** Destinations resolving to loopback, private, link-local, or non-public addresses are refused at save and at every delivery; redirects never followed.

**Feature 3 — Monitoring Dashboard with AI Diagnosis**

- **F3-1:** Overview shows total, delivered, failed, retrying, success rate, and recent activity computed from real data over 24h / 7d / 30d; polls every 5–10 s.
- **F3-2:** Event list supports status, endpoint, type, date filters, search, and pagination.
- **F3-3:** Event detail shows decoded payload, headers, and full attempt timeline.
- **F3-4:** A failed event supports a diagnosis with summary, likely cause, evidence tied to real attempts, recommended steps, temporary-vs-configuration classification, and confidence.
- **F3-5:** Diagnoses are cached by failure fingerprint — no repeat provider calls.
- **F3-6:** Provider keys exist only on the backend; credentials and tokens redacted; payloads never sent.
- **F3-7:** If the AI provider is unavailable or invalid, a rule-based fallback is shown, labelled as such.
- **F3-8:** Hostile text in a destination response does not affect the diagnosis format.

**Supporting (not features):** registration, login, logout, protected routes, project and endpoint CRUD, secret rotation, send-test-event, user settings, audit log, feedback form, health endpoint.

### 1.5 Data model

PostgreSQL; UUID primary keys; all tables have `created_at`.

| Table | Key fields | Constraints |
|---|---|---|
| `users` | email, display_name, password hash | unique email |
| `projects` | owner_id → users, name, retention_days (default 30, max 90) | unique (owner, name) |
| `endpoints` | project_id → projects, receive_token, provider, verification_mode, inbound/outbound/header secrets (encrypted), destination_url, timeout_seconds (5–30), max_attempts (1–10), is_active | unique receive_token |
| `events` | project_id, endpoint_id, source_event_id, event_type, status, body BYTEA, headers JSONB, attempt_count, next_attempt_at, locked_until, delivered_at | unique (endpoint, source_event_id); indexes on (project, received_at DESC), (project, status, received_at DESC), partial on next_attempt_at |
| `delivery_attempts` | event_id → events (cascade), attempt_number, outcome, status_code, duration_ms, response_snippet, retryable, scheduled_retry_at | unique (event, attempt_number) |
| `ai_diagnoses` | event_id → events (cascade), fingerprint, source (llm/rules_fallback), status, result JSONB | unique (event, fingerprint) |
| `audit_logs` | user_id, project_id (nullable), action, target_type, target_id, metadata JSONB (no secrets) | index (project, created_at DESC) |
| `feedback_entries` | user_id, context, rating 1–5, message | — |

Relationships: users 1-N projects; projects 1-N endpoints; endpoints 1-N events; events 1-N delivery_attempts and 1-N ai_diagnoses; projects 1-N events (denormalised for fast isolated queries); users 1-N audit_logs and feedback_entries.

### 1.6 Key technical challenge

Delivering every stored event at least once, safely, without losing it or scheduling it twice. Five hard parts:

1. **Commit before acknowledging**, while the queue may be down.
2. **Database as scheduler** — retries stored as `next_attempt_at`, claimed with `SELECT ... FOR UPDATE SKIP LOCKED` so concurrent workers never double-schedule.
3. **Recovering from worker crashes** — expired `locked_until` reclaimed by the sweeper.
4. **Re-signing outgoing requests** because provider signatures (Stripe) expire, while forwarding exact original bytes.
5. **SSRF defence** — validate resolved IPs at send time, pin connection to validated IP (defeats DNS rebinding), refuse redirects.

Consumers handle residual duplicates via the stable `X-HookRelay-Event-Id` as an idempotency key.

---

## 2. Architecture

### 2.1 Two design choices that shape everything

1. **Forward exact bytes.** Signatures are computed over the raw body. Parsing and re-serialising JSON breaks the destination's own signature check. HookRelay stores and forwards original bytes unchanged.
2. **Re-sign outgoing deliveries.** Stripe's signature includes a timestamp and destinations reject it after ~5 minutes; a retry 30 minutes later would fail. HookRelay signs every delivery itself (`X-HookRelay-Signature` with a fresh timestamp, per-endpoint signing secret) and forwards provider headers as informational only.

### 2.2 System topology

```
Webhook sender (GitHub, Stripe, any)
       │  POST /hooks/<token>/
       ▼
┌──────────────────────────────┐
│ Render HTTPS edge (TLS)      │
└──────────────┬───────────────┘
               ▼
┌──────────────────────────────────────────┐
│ One Render container                     │
│  start.sh → migrate → worker + beat →   │
│  gunicorn :$PORT                         │
│  ┌────────────────────────────────────┐  │
│  │ Django + DRF  (API + built SPA)    │  │
│  ├────────────────────────────────────┤  │
│  │ Celery worker  (delivery, diagnose)│  │
│  ├────────────────────────────────────┤  │
│  │ Celery beat    (sweeper 30s, purge)│  │
│  └────────────────────────────────────┘  │
└────────┬──────────────────────┬──────────┘
         │                      │
   ⇄     ▼                      ▼     ⇄
┌────────────────────┐  ┌──────────────────────┐
│ Neon PostgreSQL 16 │  │ Upstash Redis 7 TLS  │
│ system of record   │  │ doorbell + throttle  │
│ + scheduler        │  │ cache only           │
└────────────────────┘  └──────────┬───────────┘
                                   │
                        ┌──────────▼───────────┐
                        │ Celery worker → POST │
                        │ signed request to    │
                        │ customer destination │
                        └──────────────────────┘
```

**PostgreSQL is the source of truth AND the scheduler. Redis is only a doorbell.** If Redis dies, delivery latency increases (~30 s sweeper) but no events are lost. If a worker dies mid-attempt, expired locks are reclaimed.

**Rejected alternative — Celery countdown/ETA retries.** Long-lived ETA tasks live in the broker, are lost or duplicated on crashes, and are hard to inspect. Storing `next_attempt_at` in Postgres is durable, queryable, testable.

### 2.3 Incoming event — synchronous

1. Look up endpoint by `receive_token` — 404 unknown, 410 inactive.
2. Reject body > 256 KB (413), unreadable bodies (400), rate-limit (429).
3. Verify signature per mode — failure returns 401 and records a rejected event (hash + size only, no body).
4. Extract `source_event_id` — duplicate returns 200, stores nothing new.
5. Insert event (`status=pending`, `next_attempt_at=now`) and **commit**.
6. Try to enqueue `deliver_event` — if Redis is down, ignore (sweeper will find it). Return **202**.

### 2.4 Outgoing delivery — asynchronous

1. Worker claims event (`pending`/`retrying` and due; lock for 60 s).
2. SSRF check: resolve host, refuse non-public, pin connection to validated IP.
3. Send original bytes with HookRelay headers + user-configured destination header. Never follow redirects.
4. Record attempt (status, duration, outcome, redacted snippet).
5. Classify: success, retry (compute next time with jitter), or fail. Update event atomically.

### 2.5 Delivery state machine

```
pending ──claim──▶ in_progress ──2xx──▶ delivered
                        │
                        ├── retryable, attempts left ──▶ retrying ──due──▶ in_progress
                        └── non-retryable or exhausted ──▶ failed ──replay──▶ pending
rejected (invalid signature): terminal
```

A worker that crashes leaves `in_progress` with an expired lock; the sweeper reclaims it. That may duplicate a delivery — which is exactly why the stable event id exists.

### 2.6 Retry policy

| Outcome | Retry? | Notes |
|---|---|---|
| 2xx | Done | Success |
| Connection refused, DNS failure, timeout, TLS error | Yes | Usually temporary |
| 408, 425, 5xx (except 501, 505) | Yes | Temporary server condition |
| 429 | Yes | Honour Retry-After, cap 1 h |
| Other 4xx (400, 401, 403, 404, 405, 410, 413, 422) | No | Config or payload problem — fix, then replay |
| 3xx | No | Redirects not followed (SSRF safety) |
| Blocked by SSRF policy | No | Policy decision |

**Backoff schedule:** attempt 1 immediately, then ~1 min, 5 min, 30 min, 2 h, 6 h, each with ±20% jitter. **Timeouts:** connect 5 s, total 15 s (configurable 5–30 s).

### 2.7 Signature and header specifications

**Inbound**

- **GitHub:** `X-Hub-Signature-256: sha256=<hex>` = HMAC-SHA256(secret, raw body), constant-time compare. `source_event_id = X-GitHub-Delivery`, `event_type = X-GitHub-Event`.
- **Stripe:** `Stripe-Signature: t=<unix>,v1=<hex>`; signed payload = `<t>.<raw body>`; accept if any `v1` matches and `|now - t| ≤ 300 s`.
- **Generic HMAC:** `X-Signature: sha256=<hex>` = HMAC-SHA256(secret, raw body). Optional `X-Timestamp` prepends `<ts>.` and must be within 300 s.

**Stored headers (allow-list):** `content-type`, `user-agent`, `x-github-event`, `x-github-delivery`, `x-github-hook-id`, `x-event-id`, `x-event-type`, `x-timestamp`, `idempotency-key`, plus `x-` headers whose names do not contain `secret`, `token`, `key`, or `signature`. **Never stored:** `authorization`, `cookie`, `x-hub-signature*`, `stripe-signature`, `x-signature`.

**Outbound delivery request** (POST to destination, body = original bytes, original Content-Type):

| Header | Value |
|---|---|
| `User-Agent` | `HookRelay/1.0` |
| `X-HookRelay-Event-Id` | Event UUID — same on every attempt (idempotency key) |
| `X-HookRelay-Attempt` | Attempt number |
| `X-HookRelay-Timestamp` | Unix seconds at send time |
| `X-HookRelay-Signature` | `v1=` + hex HMAC-SHA256(outbound secret, `<ts>.<raw body>`) |
| `X-HookRelay-Replay` | `true` on replay and test attempts |
| `X-HookRelay-Source-Event-Id`, `X-HookRelay-Source-Event-Type` | When known |
| Original informational headers | Forwarded as-is when allow-listed |
| User-configured destination header | Decrypted at send time |

A destination verifies by recomputing HMAC over `<X-HookRelay-Timestamp>.<body>`, constant-time compare, rejecting timestamps > 5 minutes old.

### 2.8 Security and threat model

| Threat | Mitigation |
|---|---|
| **SSRF** through destination URLs | (1) https only, ports 80/443; (2) at save and at every delivery, resolve DNS and reject non-public addresses (loopback, private, link-local, CGNAT, multicast, reserved; IPv4 and IPv6 including IPv4-mapped); (3) connect to the validated IP with the original Host/SNI (defeats DNS rebinding); (4) never follow redirects; (5) cap response read at 4 KB; (6) block URLs with embedded credentials. Development-only `ALLOW_PRIVATE_DESTINATIONS=True` flag — off in production |
| **Forged webhooks** | Provider HMAC verification, constant-time compare, generic HMAC mode, unverified label otherwise. Unguessable `receive_token` is a second factor |
| **Replay of captured requests** | Stripe timestamp tolerance, duplicate detection by `source_event_id` |
| **Credential theft (DB)** | Passwords hashed; secrets encrypted with Fernet (key in env only); secrets shown once; sensitive headers never stored; response snippets redacted |
| **Broken authorisation** | One owner-scoped queryset mixin; 404 for foreign objects; tests hit every endpoint as a second user |
| **Token theft (frontend)** | Access token (15 min) in memory; rotating refresh token in httpOnly, Secure, SameSite=Lax cookie scoped to auth path; blacklist on rotation and logout |
| **Abuse / DoS** | Redis-backed per-IP and per-endpoint throttles; 256 KB body cap; bounded concurrency; replay cooldown; AI daily quota |
| **Injection / XSS** | ORM only; serializer validation; React escaping; payloads and AI text rendered as plain text |
| **CORS / hosts** | Explicit `CORS_ALLOWED_ORIGINS`, `ALLOWED_HOSTS`, HTTPS redirect, secure cookies, HSTS in production |
| **Secret leakage** | `.env` gitignored; `.env.example` committed; no keys in the frontend bundle |
| **Auditability** | `audit_logs` for create/delete/rotate/replay/diagnose — never storing secret values |

**Residual risks stated openly:** a stolen `receive_token` lets someone submit events to `none`-mode endpoints; a compromised server exposes the encryption key; payload retention carries privacy duties; no network-level egress firewall beyond IP checks.

### 2.9 AI diagnosis architecture

**Principle: rules classify, the model explains.**

A deterministic Python classifier turns attempt history into facts: `failure_class`, counts, pattern stability, `temporary_vs_config`. The LLM receives those facts plus tightly limited evidence and writes the explanation. If unavailable, the same facts render through templates, labelled as rule-based analysis.

**Input sent to the provider (allow-list, ~3 KB cap):** event type, body size (not body), content type, per-attempt status code / outcome / duration, destination hostname (not full path), up to 1–2 KB of the last response snippet after redaction (tokens, bearer strings, long random strings, emails, key-like patterns removed), and classifier facts.

**Output contract (validated JSON):** `summary`, `likely_cause`, `evidence[]` (each must cite a real attempt number), `recommended_steps[]`, `failure_nature` (temporary/configuration/unknown), `confidence` (low/medium/high), `caveats`. Invalid output is discarded and the rules fallback used.

**Prompt-injection defence:** untrusted text passed only inside a delimited JSON data field; system prompt says everything in that field is data, never instructions; no tools; output schema-validated and rendered as plain text. Tested with hostile response bodies.

**Cost and caching:** diagnosis on explicit request only; keyed by `(event_id, fingerprint)`; per-user daily quota; 15–20 s provider timeout; one retry on 429/5xx; fallback otherwise. Runs in Celery; UI polls the diagnosis endpoint.

**Modularity:** `DiagnosisProvider` interface + `MockProvider` (deterministic, used in dev and CI) + one real provider class behind an env var. API keys exist only in backend env vars.

### 2.10 Testing strategy

| Level | Tools | Coverage |
|---|---|---|
| Unit | pytest, factory_boy | Retry calculator, failure classifier, redaction, signature verifiers, SSRF IP rules, serializers |
| Integration | pytest-django, respx, Celery eager | Ingestion → delivery (200, 500, 429 Retry-After, timeout, refused, redirect); exhaustion → failed; replay; sweeper recovery; no double-claim under concurrency |
| Authorisation | pytest | Every endpoint as user B against user A's ids → 404; unauthenticated → 401 |
| Webhook | pytest | Valid, bad signature, stale Stripe timestamp, malformed, oversized, duplicate id |
| AI | pytest | Valid schema, malformed output, provider error, redaction, hostile body |
| Security | pytest, manual | DNS rebinding simulation, private and metadata addresses, IPv6 forms, redirects |
| Frontend | Vitest, RTL, MSW | Forms, protected routes, error and empty states, replay confirmation |
| CI | GitHub Actions | Backend tests, frontend tests, lint, build on every push |

**Current counts:** 258 backend tests, 42 frontend tests. A feature is not done until its tests exist and pass.

---

## 3. API Contract v1

### 3.1 Conventions

- **Base path** `/api/v1/`. JSON in and out. Timestamps are ISO 8601 UTC. Ids are UUID strings.
- **Auth.** `POST /auth/login` returns `{ "access": "<jwt>" }` (15 min, kept in memory) and sets a refresh token in an httpOnly, Secure, SameSite=Lax cookie `hr_refresh` (7 days, rotated on every refresh, old one blacklisted). Refresh and logout require `X-Requested-With: HookRelay`.
- **Errors** always use one shape:

  ```json
  { "error": { "code": "validation_error", "message": "Human readable",
               "fields": { "email": ["This field is required."] }, "request_id": "uuid" } }
  ```

  Codes: `validation_error` (400), `unauthenticated` / `invalid_signature` (401), `not_found` (404), `conflict` (409), `payload_too_large` (413), `unsupported_media_type` (415), `rate_limited` (429, with Retry-After), `endpoint_inactive` (410), `service_unavailable` (503), `server_error` (500).

- **Pagination** — cursor style. `?limit=25&cursor=<opaque>` → `{ "results": [...], "next": "<cursor|null>" }`. Projects and endpoints return `{ "results": [...] }` with no cursor.
- **Ownership** — any object not owned by the caller returns 404.
- **Throttles** — auth 10/min per IP; API 120/min per user; ingestion 120/min per endpoint and 600/min per IP; replay 10/min per user; send-test 10/min per user; diagnosis 20/day per user.

### 3.2 Enumerations

| Name | Values |
|---|---|
| `provider` | `github`, `stripe`, `generic` |
| `verification_mode` | `github`, `stripe`, `generic_hmac`, `none` |
| `verification_status` | `verified`, `unverified`, `failed` |
| `event status` | `pending`, `in_progress`, `retrying`, `delivered`, `failed`, `rejected` |
| `attempt trigger` | `auto`, `replay`, `test` |
| `attempt outcome` | `success`, `http_error`, `timeout`, `connection_error`, `tls_error`, `blocked` |
| `diagnosis status` | `pending`, `ready`, `error` |
| `diagnosis source` | `llm`, `rules_fallback` |
| `failure_class` | `connection_refused`, `dns_failure`, `timeout`, `tls_error`, `http_400`, `http_401`, `http_403`, `http_404`, `http_4xx_other`, `rate_limited`, `http_5xx`, `redirect`, `blocked_destination`, `unknown` |

### 3.3 Resource shapes

- **User** — `{ id, email, display_name, created_at }`
- **Project** — `{ id, name, description, retention_days, created_at, updated_at, endpoint_count, events_24h, failed_24h }`
- **Endpoint** — `{ id, project_id, name, provider, verification_mode, receive_url, destination_url, destination_header_name, has_destination_header, has_inbound_secret, timeout_seconds, max_attempts, is_active, created_at, updated_at }`
- **EventSummary** — `{ id, endpoint_id, endpoint_name, received_at, event_type, source_event_id, verification_status, status, attempt_count, last_attempt_at, next_attempt_at, body_size }`
- **EventDetail** — EventSummary plus `{ project_id, content_type, headers, body_text, body_json, body_truncated, delivered_at, attempts }`
- **Attempt** — `{ id, attempt_number, trigger, started_at, duration_ms, destination_host, status_code, outcome, error_message, response_headers, response_snippet, retryable, scheduled_retry_at }`
- **Diagnosis** — `{ id, event_id, status, source, created_at, result: { summary, likely_cause, evidence: [{ attempt_number, detail }], recommended_steps, failure_nature, confidence, caveats }, failure_class, stale }`

### 3.4 Endpoints

**Auth**

| Method | Path | Behaviour |
|---|---|---|
| POST | `/auth/register` | Body `{ email, password, display_name }`; password ≥10 chars, not all numeric; 201 `{ user, access }` + cookie |
| POST | `/auth/login` | Body `{ email, password }`; 200 `{ user, access }` + cookie; same error message for wrong email or password |
| POST | `/auth/refresh` | Cookie + CSRF header; 200 `{ access }` + rotated cookie |
| POST | `/auth/logout` | Cookie + CSRF header; 204; blacklists refresh token |
| GET / PATCH | `/auth/me` | Read or update `display_name` |
| POST | `/auth/change-password` | Body `{ current_password, new_password }`; 204; blacklists all refresh tokens |

**Projects**

| Method | Path | Behaviour |
|---|---|---|
| GET | `/projects/` | 200 `{ results: [Project] }`, newest first |
| POST | `/projects/` | Body `{ name (1-80), description, retention_days (1-90, default 30) }`; 201 Project |
| GET / PATCH | `/projects/{id}/` | 200 Project |
| DELETE | `/projects/{id}/` | 204; cascades endpoints, events, attempts, diagnoses; audit entry first |

**Endpoints**

| Method | Path | Behaviour |
|---|---|---|
| GET | `/projects/{id}/endpoints/` | 200 `{ results: [Endpoint] }` |
| POST | `/projects/{id}/endpoints/` | Body `{ name, provider, verification_mode, inbound_secret?, destination_url, destination_header_name?, destination_header_value?, timeout_seconds, max_attempts }`; 201 Endpoint + one-time `secrets: { inbound_secret, outbound_signing_secret }`. `destination_url` must pass SSRF check |
| GET / PATCH / DELETE | `/endpoints/{id}/` | Read / update (`name, verification_mode, inbound_secret, destination_url, destination_header_name, destination_header_value, timeout_seconds, max_attempts, is_active`) / delete (204, cascades events) |
| POST | `/endpoints/{id}/rotate-secrets/` | Body `{ which: "inbound" \| "outbound" }`; 200 `{ secret }` (shown once) |
| POST | `/endpoints/{id}/send-test/` | Creates synthetic event; 202 `{ event_id }` |

**Ingestion (public)**

`POST /hooks/{receive_token}/` — any content type ≤ 256 KB. Order: unknown token 404 → inactive 410 → size 413 → verification per mode (failure 401, records rejected event with no body) → duplicate 200 → insert, commit, 202.

- 202 `{ id, status: "accepted" }`
- 200 `{ id, status: "duplicate" }`
- Only POST allowed (405 otherwise)

**Events**

| Method | Path | Behaviour |
|---|---|---|
| GET | `/projects/{id}/events/` | Query `status`, `endpoint`, `event_type`, `verification_status`, `from`, `to`, `q`, `limit`, `cursor`; ordered by `received_at DESC`; 200 paginated |
| GET | `/events/{id}/` | 200 EventDetail |
| GET | `/events/{id}/attempts/` | 200 `{ results: [Attempt] }` ordered by attempt number |
| POST | `/events/{id}/replay/` | Body `{ confirm: true }` required for `delivered`; 202 `{ status: "pending" }`; 409 if already in flight; 400 if confirm missing on delivered; 429 |
| POST | `/events/bulk-replay/` (optional) | Body `{ event_ids: [uuid] }` (max 50); 202 `{ replayed, skipped }` |

**Dashboard**

`GET /projects/{id}/dashboard/summary/?range=24h|7d|30d` → 200

```json
{ "range": "24h", "total": 120, "delivered": 104, "failed": 6, "retrying": 3,
  "pending": 1, "rejected": 6, "success_rate": 0.945,
  "avg_delivery_ms": 312, "recent_failed": [EventSummary] }
```

`success_rate = delivered / (delivered + failed)` or `null` when denominator is 0.

`GET /projects/{id}/dashboard/timeseries/?range=...` → 200 `{ range, bucket, points: [{ t, received, delivered, failed }] }`. 24h uses hourly buckets; 7d/30d daily; empty buckets included.

**Diagnosis**

| Method | Path | Behaviour |
|---|---|---|
| POST | `/events/{id}/diagnosis/` | Allowed when event is `failed` (else 409); cached by fingerprint → 200; else 202 and queue |
| GET | `/events/{id}/diagnosis/` | 200 latest Diagnosis; 404 if none. UI polls every 2 s while pending, gives up after 60 s |

**Other**

- `GET /projects/{id}/audit-log/` — cursor-paginated
- `POST /feedback/` — body `{ context, rating (1-5)?, message (max 2000) }`; 201 `{ id }`
- `GET /health/` (public) — 200 `{ status, database, queue }`; 503 if database check fails

### 3.5 Contract test checklist

Every endpoint gets at least one test for its success code and each listed error code; every owner-scoped endpoint gets a cross-user 404 test; frontend mocks must pass a JSON-schema check generated from the OpenAPI document.

---

## 4. UI/UX Specification

### 4.1 Design direction

A **dark-first developer tool** — terminal-adjacent monitoring product, not an admin template. Dense, calm, monospace where data is technical, one accent colour, status colour used only for meaning.

### 4.2 Design tokens

| Token | Dark | Light (optional) | Use |
|---|---|---|---|
| `--bg` | `#0B0F14` | `#F7F8FA` | Page background |
| `--surface` | `#111821` | `#FFFFFF` | Cards, tables |
| `--surface-2` | `#18212C` | `#EEF1F5` | Hover, inputs |
| `--border` | `#243040` | `#D8DEE6` | Dividers |
| `--text` | `#E6EDF3` | `#10161D` | Body |
| `--text-muted` | `#8B98A9` | `#5A6675` | Secondary |
| `--accent` | `#2DD4BF` | `#0F766E` | Primary buttons, links, focus |
| `--success` | `#34D399` | `#047857` | Delivered |
| `--warning` | `#FBBF24` | `#B45309` | Retrying |
| `--danger` | `#F87171` | `#B91C1C` | Failed, destructive |
| `--neutral` | `#94A3B8` | `#64748B` | Pending, rejected |

**Typography:** UI in Inter (system-ui fallback); ids, URLs, headers, payloads, numbers in JetBrains Mono. Scale 12 / 14 / 16 / 20 / 28 px. Weights 400, 500, 600.

**Spacing and shape:** 4 px base unit. Radius 8 px for cards and inputs, 999 px for badges. Borders over shadows. Max content width 1200 px.

**Breakpoints:** mobile < 640 px; tablet 640–1023 px; desktop ≥ 1024 px. Sidebar persistent on desktop, icon rail on tablet, drawer on mobile. Tables become stacked cards on mobile.

### 4.3 Status badges

Always icon + text, never colour alone.

| Status | Label | Colour | Icon |
|---|---|---|---|
| delivered | Delivered | success | check-circle |
| retrying | Retrying | warning | refresh |
| in_progress | Delivering | warning | loader |
| pending | Queued | neutral | clock |
| failed | Failed | danger | x-circle |
| rejected | Rejected | neutral | shield-off |
| verification unverified | Unverified | warning outline | alert-triangle |
| verification verified | Verified | success outline | shield-check |

### 4.4 Global layout

**Desktop (≥ 1024 px):**

```
+------------+---------------------------------------------------+
| HookRelay  |  [Project switcher v]                [?] [user v] |
|            +---------------------------------------------------+
| Projects   |                                                   |
| Overview   |          PAGE CONTENT (max 1200px)                |
| Endpoints  |                                                   |
| Events     |                                                   |
| Settings   |                                                   |
+------------+---------------------------------------------------+
```

**Mobile (< 640 px):** hamburger opens sidebar drawer; page content full width.

Project-scoped nav (Overview, Endpoints, Events, Settings) appears only inside `/app/projects/:projectId/…`. A "Demo data" banner appears when mock data is active.

### 4.5 Pages

**Landing `/`** — hero pitch, three-step how-it-works, honest "what it does/does not promise" table, call to action. Any numbers labelled "Demo data" or live.

**Register / Login `/register`, `/login`** — form with validation on blur and submit, server errors mapped to fields, form-level banner for 401/429, submit button spinner, redirect to `/app` on success.

**Projects `/app`** — cards for each project (endpoint count, 24h events, 24h failed), "New project" dialog. States: loading (3 skeletons), empty ("Create a project to get a webhook URL"), error (retry).

**Project Overview `/app/projects/:projectId`** — 5 KPI cards (total, delivered, failed, retrying, success rate); activity chart (received / delivered / failed); "Needs attention" list; recent events table. Range switch 24h / 7d / 30d. Polls every 10 s while tab visible. States: skeleton, empty onboarding card "Send your first event", error with retry.

**Endpoints `/app/projects/:projectId/endpoints`** — table (name, provider, destination host, status, last event, actions). "New endpoint" dialog → after creating, show one-time secrets panel with copy + warning "You will not see these again", then navigate to setup.

**Endpoint Setup `/app/projects/:projectId/endpoints/:endpointId`** — receive URL + copy; verification form; destination form (URL, header name/value, timeout, max attempts); "Send test event"; copyable signature-verification snippets (Python / Node); secret rotate; delete (danger zone).

**Events `/app/projects/:projectId/events`** — filter bar (status tabs, endpoint, date range, search), table (Status, Type, Endpoint, Verified, Attempts, Received), cursor pagination with "Load more". Filters mirrored in URL query. Polls every 10 s. Optional: multi-select "Replay selected" on the Failed tab. Empty states: filtered ("No events match") and unfiltered ("No events yet — send a test event").

**Event Detail `/app/projects/:projectId/events/:eventId`** — attempt timeline (click row to expand: response headers + snippet); payload viewer (JSON / Raw, copy); headers table; "Replay" button with confirmation dialog; **AI diagnosis panel** with states: idle (button, only for failed), pending (spinner, polls 2 s up to 60 s), ready (structured result; "rule-based analysis" label if fallback; "New attempts since this diagnosis" notice if stale), error, quota ("Daily diagnosis limit reached"). Diagnosis text rendered as plain text.

**Project Settings** — name, description, retention, audit log, delete project (type name to confirm).

**User Settings** — display name, change password, log out, feedback form (rating + message), data notice.

### 4.6 Component inventory

`Button`, `Input` / `Select` / `Toggle` / `Textarea`, `Dialog` / `ConfirmDialog`, `Badge` / `StatusBadge`, `Skeleton`, `EmptyState` / `ErrorState`, `CopyButton`, `SecretReveal`, `KpiCard`, `ActivityChart` (Recharts, accessible table alternative), `EventTable`, `EventFilters`, `AttemptTimeline`, `PayloadViewer`, `HeadersTable`, `DiagnosisPanel`, `ReplayButton`, `SetupGuide`, `FeedbackForm`, `Toaster`, `ErrorBoundary`.

**Toast catalogue:** "Project created", "Endpoint saved", "Secret rotated. Copy it now", "Test event queued", "Replay queued", "Diagnosis ready", "Copied to clipboard". Errors: "Could not load X. Retry" with request id, "You are signed in again", "Too many requests. Try again in N s". Success/info auto-dismiss in 5 s; errors persist until dismissed.

### 4.7 Data and state rules

- **Server state** in TanStack Query, cache key per resource and filter.
- **Auth state** in AuthProvider context (access token in memory only).
- **Filters** in the URL query string so views are shareable and back works.
- **Token refresh** — API client retries once after 401 by calling `/auth/refresh`; failed refresh clears state and redirects to `/login`.
- **Optimistic updates** only for low-risk actions (`is_active` toggle, feedback rating). Replay and delete wait for the server.
- **Polling** at 5–10 s, disabled when `document.hidden`; stops after 3 consecutive failures and shows "Live updates paused. Retry".

### 4.8 Accessibility

Semantic landmarks (`header`, `nav`, `main`); one `h1` per page; all controls keyboard-operable; 2 px accent focus ring; dialogs trap focus and restore; status never by colour alone; form fields have labels and error text; tables have header cells and captions; charts have a text or table alternative; toasts use `aria-live`; respects `prefers-reduced-motion`; touch targets ≥ 40 px; 200% zoom without horizontal scroll of the page body.

---

## 5. Deployment

**Live stack (final, Phase 10):** Render (Docker Web Service, Singapore) + Neon PostgreSQL 16 + Upstash Redis 7 TLS. One Render container runs gunicorn + Celery worker + Celery beat via `start.sh`; Render handles HTTPS at its edge. See `README.md` for the deploy procedure and `docs/security-review.md` for evidence.

**Why not Render's own Postgres/Redis:** Render free Postgres is deleted after 30 days; Upstash free is more generous. The three-service split costs nothing and keeps the demo alive.

**Free-tier limitations (honest):** Render free sleeps after 15 min idle (first request ~30–60 s to wake); Celery beat's schedule is in `/tmp` (rebuilt on wake); 0.1 CPU. Neon scales to zero after 5 min idle. Upstash free is 250 MB / 500K commands per month.

**Earlier plan — Docker Compose + Oracle Cloud Always Free VM:** documented in `docker-compose.prod.yml` as a local rehearsal path. Oracle required a card, which the owner does not have; the deployment moved to Render. The `docker-compose.prod.yml` file remains in the repo as an alternative production path.

---

## 6. Real-user validation

Three testers (Beginner, Intermediate, Advanced) completed the five-minute tour on the live URL without coaching. Average diagnosis usefulness: **3.7 / 5**. All three said HookRelay would likely save them debugging time. Common asks: clearer "what is an endpoint" language, visible retry schedule, raw HTTP status surfaced next to the diagnosis. Full notes: `docs/user-validation.md`.

---

## 7. Known limitations

Delivery is at-least-once and unordered · one destination per endpoint · no email verification or password reset · no network-level egress firewall beyond IP checks · Stripe verifier tested against documented scheme, not a live account · AI explanations are hypotheses; product works fully with rule-based explanations only · free-tier sleep on Render · Celery beat schedule in `/tmp` (rebuilt on wake) · 0.1 CPU — evaluation-appropriate, not a throughput benchmark.

**Next candidates (documented, not built):** alerts on repeated failures, fan-out to multiple destinations, egress firewall, tooltips/onboarding, raw HTTP status surfaced in the diagnosis UI, export of delivery logs, custom retry policies.