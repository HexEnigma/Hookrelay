import { beforeEach, describe, expect, it } from 'vitest'
import { ApiError } from '../client'
import * as mock from './events'

const PROJECT = 'project-a'
const failure = (promise) => promise.then(() => null, (error) => error)
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

async function replayableFailedId() {
  const failed = (await mock.listEvents(PROJECT, { status: 'failed', limit: 100 })).results
  for (const item of failed) {
    const event = await mock.getEvent(item.id)
    const last = event.attempts[event.attempts.length - 1]
    if (last.status_code !== 401 && last.status_code !== 404) return item.id
  }
  throw new Error('no replayable failed event in the mock data')
}

describe('mock events service', () => {
  beforeEach(() => mock.resetMock())

  it('creates a stable, realistic data set per project', async () => {
    const first = await mock.listEvents(PROJECT, { limit: 100 })
    expect(first.results).toHaveLength(45)
    expect(first.next).toBeNull()
    mock.resetMock()
    const second = await mock.listEvents(PROJECT, { limit: 100 })
    expect(second.results.map((e) => e.event_type)).toEqual(first.results.map((e) => e.event_type))
  })

  it('paginates with a cursor and filters by status', async () => {
    const first = await mock.listEvents(PROJECT, { limit: 10 })
    expect(first.results).toHaveLength(10)
    expect(first.next).toBe('10')
    const second = await mock.listEvents(PROJECT, { limit: 10, cursor: first.next })
    expect(second.results[0].id).not.toBe(first.results[0].id)
    const failed = await mock.listEvents(PROJECT, { status: 'failed', limit: 100 })
    expect(failed.results.length).toBeGreaterThan(0)
    expect(failed.results.every((event) => event.status === 'failed')).toBe(true)
  })

  it('keeps the summary consistent and excludes rejected requests from the success rate', async () => {
    const stats = await mock.getSummary(PROJECT, '30d')
    expect(stats.delivered + stats.failed + stats.retrying + stats.pending + stats.rejected).toBe(stats.total)
    expect(stats.success_rate).toBeCloseTo(stats.delivered / (stats.delivered + stats.failed))
    const series = await mock.getTimeseries(PROJECT, '24h')
    expect(series.points).toHaveLength(24)
  })

  it('rejects an invalid range with a validation error', async () => {
    const error = await failure(mock.getSummary(PROJECT, '99d'))
    expect(error).toBeInstanceOf(ApiError)
    expect(error.status).toBe(400)
  })

  it('replays a failed event and settles it to delivered with a replay attempt', async () => {
    const id = await replayableFailedId()
    expect(await mock.replayEvent(id, {})).toEqual({ status: 'pending' })
    expect((await mock.getEvent(id)).status).toBe('pending')
    await wait(120)
    const after = await mock.getEvent(id)
    expect(after.status).toBe('delivered')
    expect(after.attempts[after.attempts.length - 1].trigger).toBe('replay')
  })

  it('requires confirmation to replay a delivered event and blocks events already in flight', async () => {
    const delivered = (await mock.listEvents(PROJECT, { status: 'delivered', limit: 1 })).results[0]
    const unconfirmed = await failure(mock.replayEvent(delivered.id, {}))
    expect(unconfirmed.status).toBe(400)
    const queued = (await mock.listEvents(PROJECT, { status: 'pending', limit: 1 })).results[0]
    const conflict = await failure(mock.replayEvent(queued.id, {}))
    expect(conflict.status).toBe(409)
  })

  it('diagnoses only failed events and serves the cached result for unchanged failure facts', async () => {
    const id = await replayableFailedId()
    const first = await mock.requestDiagnosis(id)
    expect(first.status).toBe('pending')
    await wait(120)
    const ready = await mock.getDiagnosis(id)
    expect(ready.status).toBe('ready')
    expect(ready.result.recommended_steps.length).toBeGreaterThan(0)
    const again = await mock.requestDiagnosis(id)
    expect(again.id).toBe(first.id)
    expect(again.status).toBe('ready')
    const delivered = (await mock.listEvents(PROJECT, { status: 'delivered', limit: 1 })).results[0]
    const error = await failure(mock.requestDiagnosis(delivered.id))
    expect(error.status).toBe(409)
  })

  it('can simulate server failures and unknown ids', async () => {
    mock.mockControl.setFail(true)
    expect((await failure(mock.listEvents(PROJECT))).status).toBe(500)
    mock.mockControl.setFail(false)
    expect((await failure(mock.getEvent('nope'))).status).toBe(404)
  })
})
