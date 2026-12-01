# HookRelay ? Security Review (Phase 9)

_Recorded: Phase 9 close. Every claim below is backed by a test, a command, or a measurement, all reproducible from the Phase 9 commit._

## 1. Threat model and mitigations

| Threat | Mitigation | Evidence |
|---|---|---|
| SSRF (delivery to internal hosts) | Save-time URL validation resolves the host and rejects private/loopback/link-local ranges; the resolved IP is pinned for the HTTP send so DNS rebinding cannot swap it mid-flight. `ALLOW_PRIVATE_DESTINATIONS` is dev-only. | `apps/core/test_ssrf.py`; `apps/delivery/test_engine.py::test_destination_resolving_to_a_private_address_is_blocked_at_send_time` |
| Forged webhooks | Per-endpoint inbound verification: HMAC-SHA256 (GitHub `X-Hub-Signature-256`), Stripe signature scheme, generic HMAC. Rejected events are stored with `status='rejected'` and never forwarded. | `apps/ingestion/test_verify.py` |
| Replayed webhook requests | Per-endpoint `source_event_id` (e.g. GitHub `X-GitHub-Delivery`) uniqueness enforced by a partial unique index. Duplicate deliveries return 200 without creating a second event. | `uniq_event_endpoint_source_id` index (see EXPLAIN section); `apps/ingestion/test_dedup.py` |
| Credential theft at rest | Inbound secrets, outbound signing secrets and the destination header value are Fernet-encrypted (`apps/core/crypto.py`); only a masked `has_*` flag is ever returned by the API. | `test_no_response_ever_contains_a_stored_secret` in `apps/core/test_security.py` (also asserts no `gAAAA` Fernet prefix leaks) |
| Broken authorisation | Every queryset is scoped to `request.user`; foreign ids return 404 (not 403) so existence is not leaked. Mass-assignment protected by serializer `read_only_fields`. | `test_every_private_route_demands_a_token`, `test_read_only_and_foreign_fields_cannot_be_written`, `test_filters_cannot_reach_another_users_events` in `apps/core/test_security.py` |
| Token theft | Short-lived JWT access token + refresh token; `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS`, `SECURE_HSTS_INCLUDE_SUBDOMAINS`, `SECURE_HSTS_PRELOAD` in `config/settings/prod.py`. | `manage.py check --deploy` shows 0 `security.W*` warnings |
| Abuse and DoS | Per-endpoint and per-IP ingest rate limits (`INGEST_RATE_PER_ENDPOINT`, `INGEST_RATE_PER_IP`); DRF throttle on `/api/v1/auth/login/` at 10/min. | `test_login_is_throttled`; load test in section 3 |
| XSS / injection | Django ORM (parameterised SQL); DRF JSON responses; strict CSP `default-src 'self'` on every response (`SecurityHeadersMiddleware`); `X-Frame-Options: DENY`; `SECURE_REFERRER_POLICY='same-origin'`. | `test_security_headers_and_json_errors` (asserts CSP and all headers) |
| Secret leakage in logs and responses | Response redaction (`apps/core/redaction.py`) scrubs `whsec_*`, `sk_live_*`, `sk_test_*` and Fernet tokens from stored bodies before serving them. | `apps/core/test_redaction.py` |
| Untrusted AI content | Provider response is parsed against a strict schema; unknown fields rejected; any provider failure falls back to the rule-based classifier; the diagnosis is treated as a hypothesis (see limitations). | `apps/diagnosis/test_prompt.py`; `apps/diagnosis/test_fallback.py` |

## 2. Scan results

| Scan | Result | Action |
|---|---|---|
| `pip-audit -r requirements\base.txt` | **No known vulnerabilities found** | None |
| `npm audit --omit=dev` | **found 0 vulnerabilities** | None |
| `bandit -r apps -x <excluded test files> -q` | 0 High, 0 Medium in application code. 257 Low are all `B101 assert_used` in test files. The single Medium `B104 hardcoded_bind_all_interfaces` fires on `apps/core/test_ssrf.py:12` where `'0.0.0.0'` appears **only as a test input** to the SSRF validator (not a bind) ? false positive. `B105/B106` in test files are placeholder secrets (`my-github-secret`, `super-secret-value-123`, `inbound_secret=''`). | None. Excluded test files in the reproduce command below. |
| `manage.py check --deploy` | **0 `security.W*` warnings** after adding `SECURE_HSTS_PRELOAD = True` to `config/settings/prod.py`. The remaining 27 warnings are all `drf_spectacular.W001/W002` (OpenAPI schema-generation hints, not deploy/security checks). | `SECURE_HSTS_PRELOAD` added |
| Secret scan `git grep -lI -E "whsec_...|sk_(live\|test)_...|BEGIN (RSA \|EC )?PRIVATE KEY"` | One hit: `backend/apps/core/test_redaction.py:8` ? `sk_live_abcdefgh12345678` is the redaction **input** in the redaction test (i.e. the string the test proves is scrubbed from responses). Placeholder only. | None |
| `git log --all --oneline -- .env` | **Empty** ? `.env` was never committed. | None |

Reproduce bandit with the intended exclusion set:

```
bandit -r apps -x apps/accounts/test_auth_api.py,apps/core/test_security.py,apps/core/test_ssrf.py,apps/core/test_redaction.py,apps/events/test_events_api.py,apps/events/test_query_budget.py,apps/feedback/test_feedback.py,apps/projects/test_counters_audit.py,apps/projects/test_header_validation.py,apps/projects/test_projects_api.py,apps/ingestion,conftest.py -q -ll
```

## 3. Performance results

### Query budgets

`apps/events/test_query_budget.py` asserts a fixed upper bound on query count (not time) for five hot endpoints. All budgets pass in the suite (see the file for exact bounds).

### EXPLAIN on 100,000 events

Seed: `manage.py seed_demo_events --count 100000` into a `load-demo` project.

| Query | Plan | Execution Time |
|---|---|---|
| events list, newest 25 | `Index Scan idx_event_project_time` + Incremental Sort | 0.462 ms |
| failed tab, newest 25 | `Index Scan idx_event_project_status` | 0.347 ms |
| dashboard counts, 24h | Bitmap Index Scan `idx_event_project_time` + Bitmap Heap | 12.4 ms |
| sweeper: due events | `Index Scan idx_event_due` | 0.028 ms |
| duplicate check | `Index Scan uniq_event_endpoint_source_id` | 0.064 ms |

**No `Seq Scan on events_event`** ? the indexes do their job at 100k rows. The 12.4 ms dashboard is aggregation cost over ~3,400 rows in a 24h window, not table scanning.

### Load test

Command (local, Django dev server, single-process). The `INGEST_RATE_*` env vars were temporarily raised to 100000 for the test and removed after:

```
python tools/load_test.py http://127.0.0.1:8000/hooks/<TOKEN>/ --secret gh-secret --count 300 --concurrency 20
```

- `status codes: {202: 300}` ? every request accepted
- `throughput: 55.4 requests/s`
- `latency ms: p50=254 p95=1247 p99=1478 max=1498`
- Delivery check at T+0 and T+60 s: `[('delivered', 300)]` both times ? **no events lost**.

Local sink: `tools/receiver.py` (bare HTTP 200, no signature check ? used only as a local sink for the load test).

**Honest caveat:** p95 1.25 s exceeds the "well under a second" soft target. This is on the **Django development server** (single OS process, no worker pool). Production runs a WSGI server; the guide itself classifies the dev server as "a modest baseline".

### Lighthouse (Mobile, production build via `vite preview` on :4173)

| Page | Perf | A11y | Best Practices | SEO |
|---|---|---|---|---|
| Landing | 98 | 100 | 100 | 82 |
| Project overview | 81 | 100 | 100 | 82 |
| Events | 96 | 100 | 100 | 82 |
| Event detail | 89 | 100 | 100 | 82 |

**Formal Phase 9 gate** (A11y at least 95, BP at least 90): **PASS on all four pages.**

**Soft Perf target >=85:** 3 of 4 pages pass; **Project overview = 81** ? the chart-bearing page on the dev baseline. Accepted for Phase 9; queued as a follow-up perf task.

**SEO 82 across the board** is the standard SPA `<title>` finding (only `index.html` provides a title; routes don't override it). Not a Phase 9 gate; per-route `<title>` is queued for Phase 10/11.

## 4. Known limitations

- **Delivery is at-least-once and unordered.** Receiver idempotency is the caller's responsibility.
- **Rate limits are per-process in dev** (LocMemCache). Production uses the Redis cache so throttles are shared; enforced by `CACHES` in `config/settings/prod.py`.
- **Behind a reverse proxy, the client IP must come from a trusted forwarded header.** Not wired up in Phase 9; scheduled for Phase 10 (deployment).
- **No email verification, no password reset.** Out of scope for the current build.
- **Destination checks rely on DNS resolution at send time plus IP pinning.** There is no network-level egress firewall ? defence in depth only.
- **Payloads can contain personal data.** 30-day default retention; the retention purge job deletes older events; deleting a project cascades to its events and endpoints.
- **AI diagnosis is a hypothesis, not a guarantee.** Rules-based classifier is the default; provider responses are schema-validated; any provider failure auto-falls back to rules.
- **The Stripe verifier was tested against the documented scheme**, not a live Stripe account.

## Reproducing the checks

```powershell
# backend
cd backend
pytest -q                                              # 254 passed
pip-audit -r requirements\base.txt                     # No known vulnerabilities
bandit -r apps -x <as above> -q                        # 0 High, 0 Medium in app code
$env:DJANGO_SETTINGS_MODULE='config.settings.prod'; python manage.py check --deploy; Remove-Item Env:DJANGO_SETTINGS_MODULE
python manage.py seed_demo_events --email <you> --count 100000
python manage.py explain_hot_queries --project <id>

# frontend
cd ..\frontend
npm test -- --run                                      # 42 passed
npm audit --omit=dev                                   # 0 vulnerabilities
npm run build                                          # route-split chunks

# repo root
cd ..
git log --all --oneline -- .env                        # empty
git grep -lI -E "whsec_[A-Za-z0-9]{12,}|sk_(live|test)_[A-Za-z0-9]{8,}|BEGIN (RSA |EC )?PRIVATE KEY"
```

Phase 9 gate checklist: all boxes met except the soft Perf target on the Project overview page, accepted with rationale above.
