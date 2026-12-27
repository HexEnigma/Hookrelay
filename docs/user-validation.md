# Real-user validation

Three testers completed the five-minute tour on the live URL `https://hookrelay-he82.onrender.com` without coaching. Notes below are transcribed from the tester sheets; names are omitted.

## Testers

| ID | Experience level |
|----|------------------|
| T1 | Beginner — first-time user, limited technical knowledge |
| T2 | Intermediate — some experience with APIs and backend development |
| T3 | Advanced — familiar with distributed systems and API integrations |

## What they did

Register → create project → create endpoint → send test event → watch a flaky destination fail and retry → diagnose a failed delivery → replay → feedback form. Destinations were the built-in demo sinks (`/demo-sink/ok/`, `/flaky/`, `/always-fails/`).

## Results

| Tester | Setup alone? | Diagnosis usefulness | Would save time? | Main issue |
|--------|--------------|---------------------|------------------|------------|
| T1 | yes | 4/5 | probably yes | endpoint concept unclear at creation |
| T2 | yes | 4/5 | yes | clarity on `max_attempts` × retry interaction |
| T3 | yes | 3/5 | yes | delivery lifecycle / backoff visibility; diagnosis should cite raw HTTP |

Time to first captured event was not formally timed — all three completed the tour in one sitting without help.

## Verbatim answers (selected)

**T1 — Beginner**
- "I wasn't entirely sure what an endpoint was when creating one. The instructions helped."
- "I understood that it failed initially and automatically tried again. However, I wasn't sure whether I needed to refresh the page to see the updated status."
- "The explanation was helpful because it used understandable language instead of technical error messages."
- "Probably yes, especially for someone who doesn't regularly work with webhooks."
- Wants: "small tooltips or descriptions for technical terms like endpoint, delivery attempts, and retry" + "a guided onboarding tutorial".

**T2 — Intermediate**
- "I would like more clarity about how max attempts and retry behavior interact."
- "Seeing the status transition from Queued to Retrying and eventually Delivered would make the feature particularly useful."
- "Plain-English explanations are useful, but I'd also like to see the original HTTP response code and error details alongside the AI diagnosis."
- "Yes. Especially when managing multiple webhook integrations and investigating intermittent failures."
- Wants: "timestamps, HTTP response codes, response bodies, and retry history in one place"; "webhook signing verification, better filtering for events, inspect request and response payloads".

**T3 — Advanced**
- "I would appreciate more visibility into the delivery lifecycle. In particular, how the retry schedule is determined and whether the system distinguishes between temporary and permanent failures."
- "The automatic retry workflow is a useful feature. However, I'd want to understand the backoff strategy and whether retry attempts are configurable."
- "AI-generated explanations are useful for quick debugging, but I would want the diagnosis to reference the actual HTTP status, response body, and relevant delivery attempt before trusting its conclusions."
- "Yes, particularly during development and integration testing."
- Wants: "webhook signature verification, custom retry policies, event filtering and search, exportable delivery logs, notifications when repeated deliveries fail".

## Findings and changes

| # | Finding | Source | Already addressed? | Change made |
|---|---------|--------|--------------------|-------------|
| 1 | The concept of an "endpoint" is unclear at creation time | T1 | Partly — `docs/business-guide.md` explains it in plain English; onboarding UI does not | Documented; UI tooltip / onboarding deferred to v1.1 |
| 2 | Unclear whether the event page auto-updates after a retry | T1 | Yes — the event page polls every 5 s and the events list every 10 s | Documented in the events UI text; no code change |
| 3 | `max_attempts` × retry-schedule interaction not surfaced | T2 | No | Retry schedule is documented in `docs/blueprint.md` and `docs/api-contract.md`; surfacing it in the endpoint form deferred to v1.1 |
| 4 | Diagnosis panel should cite raw HTTP status / attempt more prominently | T2, T3 | Partly — the diagnosis **evidence** array already cites attempt numbers and status; UI hierarchy puts it lower than the summary | Documented; UI reorder deferred to v1.1 |
| 5 | Backoff schedule not visible in the UI | T3 | No — schedule is documented but not shown | Documented; showing it in the endpoint / event pages deferred to v1.1 |
| 6 | Event detail could gather timestamps, codes, bodies, retry history in one place | T2, T3 | Partly — attempt timeline, payload viewer, headers table exist on the page | Noted; would require layout rework — deferred |
| 7 | Export delivery logs, notifications on repeated failures | T3 | No | Future features (documented in README "Known limitations" / "Next") |

## Summary

- All three testers completed the tour **alone, in one sitting, without coaching or bugs hit**.
- Diagnosis usefulness average: **3.7/5** (4, 4, 3).
- **100%** would "probably yes" or "yes" save them debugging time.
- The one feature they all wanted more of: **visibility** — of the retry schedule, of the raw HTTP response next to the diagnosis, of the lifecycle states.
- No setup failure, no bug report, no page-blank incident.

## What we changed as a result

- Added `docs/business-guide.md` — a plain-English tour that defines "endpoint", "retry", "attempt", and the demo destinations in the language the testers asked for.
- Documented the retry schedule and the `max_attempts` semantics clearly in the README and blueprint.
- The remaining asks (tooltips, onboarding tutorial, UI reorder of the diagnosis evidence, backoff visibility, export, notifications) are recorded here as **v1.1 candidates** and reflected in the "Known limitations" / "Next" sections of the README. They are not marked as done because they were not built.

## Not done this round

External tester sessions were **3** — meeting the 3–5 target. Larger samples, longer sessions, and inter-session code changes (fix → re-test → re-fix) were out of scope for the time available and would have destabilised the deployed build during the demo.