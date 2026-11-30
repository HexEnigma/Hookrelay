import { ApiError } from '../client'

const MINUTE = 60 * 1000
const HOUR = 60 * MINUTE
const DAY = 24 * HOUR
const IS_TEST = import.meta.env.MODE === 'test'
const SETTLE_MS = IS_TEST ? 50 : 2500
const DIAGNOSIS_MS = IS_TEST ? 50 : 1800
const DAILY_DIAGNOSES = 20
const RANGES = { '24h': DAY, '7d': 7 * DAY, '30d': 30 * DAY }

const control = { fail: false, latency: IS_TEST ? 0 : 450 }
export const mockControl = {
  setFail: (value) => {
    control.fail = Boolean(value)
  },
  setLatency: (ms) => {
    control.latency = ms
  },
}
if (typeof window !== 'undefined') window.hookrelayMock = mockControl

async function gate() {
  if (control.latency) {
    await new Promise((resolve) => setTimeout(resolve, control.latency * (0.6 + Math.random() * 0.8)))
  }
  if (control.fail) {
    throw new ApiError({
      status: 500,
      code: 'server_error',
      message: 'Simulated server failure (mock layer).',
      requestId: 'mock-request',
    })
  }
}

// ---- deterministic pseudo-random helpers -------------------------------------------------
function hashString(text) {
  let h = 2166136261
  for (let i = 0; i < text.length; i += 1) {
    h ^= text.charCodeAt(i)
    h = Math.imul(h, 16777619)
  }
  return h >>> 0
}

function makeRandom(seed) {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6d2b79f5) | 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

const pick = (random, list) => list[Math.floor(random() * list.length)]
const hex = (random, length) =>
  Array.from({ length }, () => Math.floor(random() * 16).toString(16)).join('')
const uuidLike = (random) => [8, 4, 4, 4, 12].map((size) => hex(random, size)).join('-')
const iso = (ms) => new Date(ms).toISOString()

// ---- scenario data -----------------------------------------------------------------------
const DESTINATION_HOST = 'my-shop.example.com'
const SOURCES = [
  { id: 'mock-endpoint-github', name: 'GitHub pushes', provider: 'github', types: ['push', 'push', 'pull_request', 'issues', 'ping'] },
  { id: 'mock-endpoint-stripe', name: 'Stripe payments', provider: 'stripe', types: ['payment_intent.succeeded', 'payment_intent.succeeded', 'invoice.paid', 'charge.refunded'] },
]

const SUCCESS = {
  status: 200,
  outcome: 'success',
  retryable: false,
  headers: { 'content-type': 'application/json' },
  snippet: JSON.stringify({ ok: true }),
}
const FAILURES = {
  http_503: { status: 503, outcome: 'http_error', retryable: true, headers: { 'content-type': 'text/html' }, snippet: '<html><body><h1>503 Service Unavailable</h1></body></html>' },
  timeout: { outcome: 'timeout', retryable: true, duration: 15000, error: 'Request timed out after 15 s' },
  refused: { outcome: 'connection_error', retryable: true, duration: 12, error: 'Connection refused' },
  http_401: { status: 401, outcome: 'http_error', retryable: false, headers: { 'content-type': 'application/json' }, snippet: JSON.stringify({ error: 'invalid api key' }) },
  http_404: { status: 404, outcome: 'http_error', retryable: false, headers: { 'content-type': 'text/html' }, snippet: 'Cannot POST /webhooks' },
}

// Offsets of attempts 1..6 from the moment the event was received (1 m, 5 m, 30 m, 2 h, 6 h backoff).
const CUMULATIVE = [0, 1 * MINUTE, 6 * MINUTE, 36 * MINUTE, 156 * MINUTE, 516 * MINUTE]

const SCENARIOS = {
  delivered_first: { plan: ['ok'], final: 'delivered', age: [0, 7 * DAY] },
  delivered_after_retries: { plan: ['http_503', 'refused', 'ok'], final: 'delivered', age: [HOUR, 7 * DAY] },
  failed_503: { plan: Array(6).fill('http_503'), final: 'failed', age: [9 * HOUR, 6 * DAY] },
  failed_timeout: { plan: Array(6).fill('timeout'), final: 'failed', age: [9 * HOUR, 6 * DAY] },
  failed_refused: { plan: Array(6).fill('refused'), final: 'failed', age: [9 * HOUR, 6 * DAY] },
  failed_401: { plan: ['http_401'], final: 'failed', age: [10 * MINUTE, 20 * HOUR] },
  failed_404: { plan: ['http_404'], final: 'failed', age: [10 * MINUTE, 20 * HOUR] },
  retrying_503: { plan: ['http_503', 'http_503'], final: 'retrying', age: [20 * 1000, 150 * 1000] },
  pending: { plan: [], final: 'pending', age: [3000, 10000] },
  rejected: { plan: [], final: 'rejected', age: [0, 5 * DAY] },
}

const DISTRIBUTION = [
  ['delivered_first', 26], ['delivered_after_retries', 5], ['failed_503', 2], ['failed_timeout', 1],
  ['failed_refused', 1], ['failed_401', 1], ['failed_404', 1], ['retrying_503', 3], ['pending', 1], ['rejected', 4],
]

function buildBody(source, type, random) {
  if (source.provider === 'github') {
    return {
      ref: 'refs/heads/main',
      repository: { full_name: 'demo/my-shop' },
      sender: { login: 'octocat' },
      head_commit: { id: hex(random, 40), message: 'Update checkout flow' },
    }
  }
  return {
    id: 'evt_' + hex(random, 14),
    type,
    data: { object: { id: 'pi_' + hex(random, 14), amount: 1000 + Math.floor(random() * 9000), currency: 'usd' } },
  }
}

function buildHeaders(source, type, random) {
  if (source.provider === 'github') {
    return {
      'content-type': 'application/json',
      'user-agent': 'GitHub-Hookshot/' + hex(random, 7),
      'x-github-event': type,
      'x-github-delivery': uuidLike(random),
    }
  }
  return { 'content-type': 'application/json', 'user-agent': 'Stripe/1.0 (+https://stripe.com/docs/webhooks)' }
}

function makeAttempt(number, startedMs, spec, random) {
  return {
    id: 'att-' + hex(random, 8),
    attempt_number: number,
    trigger: 'auto',
    started_at: iso(startedMs),
    duration_ms: spec.duration !== undefined ? spec.duration : 150 + Math.floor(random() * 300),
    destination_host: DESTINATION_HOST,
    status_code: spec.status !== undefined ? spec.status : null,
    outcome: spec.outcome,
    error_message: spec.error || '',
    response_headers: spec.headers || {},
    response_snippet: spec.snippet || '',
    retryable: Boolean(spec.retryable),
    scheduled_retry_at: null,
  }
}

// Recomputes the derived fields after attempts change.
function refresh(event) {
  const last = event.attempts[event.attempts.length - 1]
  event.attempt_count = event.attempts.length
  event.last_attempt_at = last ? last.started_at : null
  event.delivered_at = last && last.outcome === 'success' ? iso(Date.parse(last.started_at) + last.duration_ms) : null
}

function buildEvent(projectId, scenarioName, index, random, now) {
  const scenario = SCENARIOS[scenarioName]
  const source = pick(random, SOURCES)
  const type = pick(random, source.types)
  const [minAge, maxAge] = scenario.age
  const receivedMs = now - (minAge + random() * (maxAge - minAge))
  const body = buildBody(source, type, random)
  const text = JSON.stringify(body)
  const rejected = scenarioName === 'rejected'
  const event = {
    id: 'mock_' + projectId + '_' + index,
    project_id: projectId,
    endpoint_id: source.id,
    endpoint_name: source.name,
    received_at: iso(receivedMs),
    event_type: type,
    source_event_id: source.provider === 'github' ? uuidLike(random) : body.id,
    verification_status: rejected ? 'failed' : 'verified',
    status: scenario.final,
    attempt_count: 0,
    last_attempt_at: null,
    next_attempt_at: null,
    body_size: rejected ? 0 : text.length,
    content_type: 'application/json',
    headers: buildHeaders(source, type, random),
    body_text: rejected ? null : text,
    body_json: rejected ? null : body,
    body_truncated: false,
    delivered_at: null,
    attempts: [],
    _receivedMs: receivedMs,
    _failureKey: scenario.plan[scenario.plan.length - 1] || null,
    _settle: null,
  }
  scenario.plan.forEach((key, i) => {
    const spec = key === 'ok' ? SUCCESS : FAILURES[key]
    const startedMs = scenarioName === 'retrying_503' ? receivedMs + i * 10000 : receivedMs + CUMULATIVE[i]
    event.attempts.push(makeAttempt(i + 1, startedMs, spec, random))
  })
  refresh(event)
  if (scenarioName === 'retrying_503') {
    const nextMs = Date.parse(event.last_attempt_at) + 5 * MINUTE
    event.next_attempt_at = iso(nextMs)
    event._settle = { at: nextMs, outcome: 'ok', trigger: 'auto' }
  }
  if (scenarioName === 'pending') {
    event.next_attempt_at = event.received_at
    event._settle = { at: receivedMs + 12000, outcome: 'ok', trigger: 'auto' }
  }
  return event
}

// ---- in-memory store ---------------------------------------------------------------------
const projects = new Map()
const diagnoses = new Map()
let diagnosisCount = 0

export function resetMock() {
  projects.clear()
  diagnoses.clear()
  diagnosisCount = 0
  control.fail = false
  control.latency = IS_TEST ? 0 : 450
}

// Moves queued, retrying and replayed events forward once their time has come.
function settle(event) {
  const pending = event._settle
  if (!pending || Date.now() < pending.at) return
  event._settle = null
  const spec = pending.outcome === 'ok' ? SUCCESS : FAILURES[pending.failure]
  const number = event.attempts.length + 1
  const attempt = makeAttempt(number, pending.at, spec, makeRandom(hashString(event.id + number)))
  attempt.trigger = pending.trigger
  event.attempts.push(attempt)
  event.status = pending.outcome === 'ok' ? 'delivered' : 'failed'
  event.next_attempt_at = null
  refresh(event)
}

function projectEvents(projectId) {
  if (!projects.has(projectId)) {
    const random = makeRandom(hashString(projectId))
    const now = Date.now()
    const events = []
    let index = 0
    for (const [name, count] of DISTRIBUTION) {
      for (let n = 0; n < count; n += 1) {
        events.push(buildEvent(projectId, name, index, random, now))
        index += 1
      }
    }
    events.sort((a, b) => b._receivedMs - a._receivedMs)
    projects.set(projectId, events)
  }
  const events = projects.get(projectId)
  events.forEach(settle)
  return events
}

function findEvent(id) {
  const parts = String(id).split('_')
  const event = parts[0] === 'mock' && parts[1] ? projectEvents(parts[1]).find((item) => item.id === id) : null
  if (!event) throw new ApiError({ status: 404, code: 'not_found', message: 'Not found.', requestId: 'mock-request' })
  return event
}

function summary(event) {
  return {
    id: event.id,
    endpoint_id: event.endpoint_id,
    endpoint_name: event.endpoint_name,
    received_at: event.received_at,
    event_type: event.event_type,
    source_event_id: event.source_event_id,
    verification_status: event.verification_status,
    status: event.status,
    attempt_count: event.attempt_count,
    last_attempt_at: event.last_attempt_at,
    next_attempt_at: event.next_attempt_at,
    body_size: event.body_size,
  }
}

const clone = (value) => JSON.parse(JSON.stringify(value))

// ---- events ------------------------------------------------------------------------------
export async function listEvents(projectId, params = {}) {
  await gate()
  const statuses = params.status ? String(params.status).split(',') : null
  const term = params.q ? String(params.q).trim().toLowerCase() : ''
  const from = params.from ? Date.parse(params.from) : null
  const to = params.to ? Date.parse(params.to) : null
  const list = projectEvents(projectId).filter((event) => {
    if (statuses && !statuses.includes(event.status)) return false
    if (params.endpoint && event.endpoint_id !== params.endpoint) return false
    if (params.event_type && event.event_type !== params.event_type) return false
    if (params.verification_status && event.verification_status !== params.verification_status) return false
    if (from && event._receivedMs < from) return false
    if (to && event._receivedMs > to) return false
    if (term) {
      const haystack = [event.event_type, event.source_event_id || '', event.id].join(' ').toLowerCase()
      if (!haystack.includes(term)) return false
    }
    return true
  })
  const limit = Math.min(Number(params.limit) || 25, 100)
  const offset = Number(params.cursor) || 0
  return {
    results: list.slice(offset, offset + limit).map(summary),
    next: offset + limit < list.length ? String(offset + limit) : null,
  }
}

export async function getEvent(id) {
  await gate()
  const event = findEvent(id)
  return clone({
    ...summary(event),
    project_id: event.project_id,
    content_type: event.content_type,
    headers: event.headers,
    body_text: event.body_text,
    body_json: event.body_json,
    body_truncated: event.body_truncated,
    delivered_at: event.delivered_at,
    attempts: event.attempts,
  })
}

export async function replayEvent(id, body = {}) {
  await gate()
  const event = findEvent(id)
  if (event.status !== 'failed' && event.status !== 'delivered') {
    throw new ApiError({ status: 409, code: 'conflict', message: 'This event is already queued or in progress.', requestId: 'mock-request' })
  }
  if (event.status === 'delivered' && !body.confirm) {
    throw new ApiError({ status: 400, code: 'validation_error', message: 'Confirm the replay of a delivered event.', fields: { confirm: ['This field is required.'] }, requestId: 'mock-request' })
  }
  const failsAgain = event.status === 'failed' && (event._failureKey === 'http_401' || event._failureKey === 'http_404')
  event.status = 'pending'
  event.next_attempt_at = iso(Date.now())
  event._settle = { at: Date.now() + SETTLE_MS, outcome: failsAgain ? 'fail' : 'ok', failure: event._failureKey, trigger: 'replay' }
  return { status: 'pending' }
}

// ---- dashboard ---------------------------------------------------------------------------
function rangeMs(range) {
  if (!RANGES[range]) {
    throw new ApiError({ status: 400, code: 'validation_error', message: 'Invalid range.', fields: { range: ['Use 24h, 7d or 30d.'] }, requestId: 'mock-request' })
  }
  return RANGES[range]
}

export async function getSummary(projectId, range = '24h') {
  await gate()
  const since = Date.now() - rangeMs(range)
  const inRange = projectEvents(projectId).filter((event) => event._receivedMs >= since)
  const count = (...statuses) => inRange.filter((event) => statuses.includes(event.status)).length
  const delivered = count('delivered')
  const failed = count('failed')
  const durations = inRange
    .flatMap((event) => event.attempts)
    .filter((attempt) => attempt.outcome === 'success')
    .map((attempt) => attempt.duration_ms)
  return {
    range,
    total: inRange.length,
    delivered,
    failed,
    retrying: count('retrying', 'in_progress'),
    pending: count('pending'),
    rejected: count('rejected'),
    success_rate: delivered + failed > 0 ? delivered / (delivered + failed) : null,
    avg_delivery_ms: durations.length ? Math.round(durations.reduce((a, b) => a + b, 0) / durations.length) : null,
    recent_failed: inRange.filter((event) => event.status === 'failed').slice(0, 5).map(summary),
  }
}

export async function getTimeseries(projectId, range = '24h') {
  await gate()
  rangeMs(range)
  const bucketMs = range === '24h' ? HOUR : DAY
  const buckets = range === '24h' ? 24 : range === '7d' ? 7 : 30
  const end = Math.floor(Date.now() / bucketMs) * bucketMs + bucketMs
  const events = projectEvents(projectId)
  const points = []
  for (let i = 0; i < buckets; i += 1) {
    const start = end - (buckets - i) * bucketMs
    const inBucket = events.filter((event) => event._receivedMs >= start && event._receivedMs < start + bucketMs)
    points.push({
      t: iso(start),
      received: inBucket.length,
      delivered: inBucket.filter((event) => event.status === 'delivered').length,
      failed: inBucket.filter((event) => event.status === 'failed').length,
    })
  }
  return { range, bucket: range === '24h' ? 'hour' : 'day', points }
}

// ---- diagnosis ---------------------------------------------------------------------------
const TEMPLATES = {
  connection_refused: {
    summary: 'Every delivery attempt failed because the destination refused the connection.',
    cause: 'The application at the destination is not running, is not listening on that host and port, or a firewall is blocking HookRelay.',
    steps: ['Check that your application is running and reachable from the internet.', 'Confirm the destination URL, host and port in the endpoint settings.', 'Check firewall or hosting rules that might block external requests.', 'After fixing it, replay the event.'],
    nature: 'configuration', confidence: 'high',
    caveats: 'HookRelay cannot see inside your network; this is inferred from the connection error only.',
  },
  timeout: {
    summary: 'The destination did not answer within the timeout on any attempt.',
    cause: 'Your application is too slow to respond, is overloaded, or does heavy work before replying.',
    steps: ['Return a 2xx response quickly and process the event in the background.', 'Check your application logs for slow requests around the attempt times.', 'If the work really needs longer, raise the endpoint timeout (up to 30 s).', 'Replay the event once the endpoint responds quickly.'],
    nature: 'temporary', confidence: 'medium',
    caveats: 'A timeout can also be caused by a network problem between HookRelay and your destination.',
  },
  http_5xx: {
    summary: 'The destination answered with a server error (HTTP 5xx) on every attempt.',
    cause: 'Your application or the service in front of it (a proxy or hosting platform) is failing or temporarily unavailable.',
    steps: ['Open your application logs at the attempt times and look for the error.', 'Check whether your hosting platform had an outage or a deploy in progress.', 'Fix the underlying error, then replay the event.'],
    nature: 'temporary', confidence: 'medium',
    caveats: 'The response body is only a hint; the real cause is in your server logs.',
  },
  http_401: {
    summary: 'The destination rejected the request as unauthorised (HTTP 401).',
    cause: 'The destination expects credentials that the request does not carry, or the configured credential is wrong or expired.',
    steps: ['In the endpoint settings, add or update the destination header (for example Authorization).', 'Check that the credential has not expired or been rotated.', 'Replay the event after saving the new settings.'],
    nature: 'configuration', confidence: 'high',
    caveats: 'The destination may also reject the request for another reason and use 401 loosely.',
  },
  http_404: {
    summary: 'The destination answered that the requested path does not exist (HTTP 404).',
    cause: 'The destination URL path is wrong, or your application has no route that accepts this POST request.',
    steps: ['Compare the destination URL with the route your application exposes for webhooks.', 'Check that the route accepts POST requests and is deployed.', 'Correct the URL in the endpoint settings and replay the event.'],
    nature: 'configuration', confidence: 'high',
    caveats: 'A 404 can also come from a proxy that does not forward this path.',
  },
  unknown: {
    summary: 'The delivery failed, but the available evidence does not point to one cause.',
    cause: 'There is not enough information to say.',
    steps: ['Look at the attempt details and your server logs.', 'Replay the event to see whether the problem persists.'],
    nature: 'unknown', confidence: 'low',
    caveats: 'Treat this as a starting point, not a conclusion.',
  },
}

function classify(event) {
  const last = event.attempts[event.attempts.length - 1]
  if (!last) return 'unknown'
  if (last.outcome === 'timeout') return 'timeout'
  if (last.outcome === 'connection_error') return 'connection_refused'
  if (last.status_code === 401) return 'http_401'
  if (last.status_code === 404) return 'http_404'
  if (last.status_code >= 500) return 'http_5xx'
  return 'unknown'
}

const fingerprint = (event) => event.attempts.map((a) => a.outcome + ':' + (a.status_code === null ? '-' : a.status_code)).join('|')

function buildResult(event, failureClass) {
  const template = TEMPLATES[failureClass]
  const first = event.attempts[0]
  const last = event.attempts[event.attempts.length - 1]
  const evidence = [{ attempt_number: first.attempt_number, detail: 'Attempt ' + first.attempt_number + ': ' + (first.status_code || first.error_message || first.outcome) }]
  if (last.attempt_number !== first.attempt_number) {
    evidence.push({ attempt_number: last.attempt_number, detail: 'Attempt ' + last.attempt_number + ': ' + (last.status_code || last.error_message || last.outcome) })
  }
  evidence.push({ attempt_number: last.attempt_number, detail: event.attempts.length + ' attempt(s) recorded, ' + (last.retryable ? 'all retryable' : 'not retryable') })
  return {
    summary: template.summary,
    likely_cause: template.cause,
    evidence,
    recommended_steps: template.steps,
    failure_nature: template.nature,
    confidence: template.confidence,
    caveats: template.caveats,
  }
}

function viewOf(record, event) {
  const ready = record.status === 'pending' && Date.now() >= record._readyAt
  if (ready) {
    record.status = 'ready'
    record.result = buildResult(event, record.failure_class)
  }
  const { _readyAt, fingerprint: printed, ...visible } = record // eslint-disable-line no-unused-vars
  return clone({ ...visible, stale: printed !== fingerprint(event) })
}

export async function requestDiagnosis(id) {
  await gate()
  const event = findEvent(id)
  if (event.status !== 'failed') {
    throw new ApiError({ status: 409, code: 'conflict', message: 'Only failed events can be diagnosed.', requestId: 'mock-request' })
  }
  const existing = diagnoses.get(id)
  if (existing && existing.fingerprint === fingerprint(event)) return viewOf(existing, event) // cached: no new AI call
  if (diagnosisCount >= DAILY_DIAGNOSES) {
    throw new ApiError({ status: 429, code: 'rate_limited', message: 'Daily diagnosis limit reached.', requestId: 'mock-request' })
  }
  const failureClass = classify(event)
  const record = {
    id: 'diag_' + id,
    event_id: id,
    status: 'pending',
    source: failureClass === 'http_5xx' || failureClass === 'timeout' ? 'llm' : 'rules_fallback',
    created_at: iso(Date.now()),
    result: null,
    failure_class: failureClass,
    fingerprint: fingerprint(event),
    _readyAt: Date.now() + DIAGNOSIS_MS,
  }
  diagnoses.set(id, record)
  diagnosisCount += 1
  return viewOf(record, event)
}

export async function getDiagnosis(id) {
  await gate()
  const event = findEvent(id)
  const record = diagnoses.get(id)
  if (!record) throw new ApiError({ status: 404, code: 'not_found', message: 'Not found.', requestId: 'mock-request' })
  return viewOf(record, event)
}

export async function sendTestEvent(endpointId, projectId) {
  await gate()
  const events = projectEvents(projectId)
  const index = 1000 + events.length
  const random = makeRandom(hashString(endpointId + ':' + index))
  const event = buildEvent(projectId, 'pending', index, random, Date.now())
  event.event_type = 'hookrelay.test'
  events.unshift(event)
  return { event_id: event.id }
}
