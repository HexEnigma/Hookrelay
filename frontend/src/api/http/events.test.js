import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import { server } from '../../test/server'
import * as events from './events'

function capture(method, pattern, body = {}) {
  const seen = {}
  server.use(
    http[method](pattern, async ({ request }) => {
      seen.url = new URL(request.url)
      seen.body = method === 'post' ? await request.text() : null
      return HttpResponse.json(body)
    }),
  )
  return seen
}

describe('real events API client', () => {
  it('builds the list query and leaves out empty filters', async () => {
    const seen = capture('get', '*/api/v1/projects/p1/events/', { results: [], next: null })
    await events.listEvents('p1', { status: 'failed,retrying', q: '', endpoint: undefined, from: '2026-11-01T00:00:00Z', limit: 25, cursor: 'abc' })
    expect(seen.url.pathname).toBe('/api/v1/projects/p1/events/')
    expect(Object.fromEntries(seen.url.searchParams)).toEqual({
      status: 'failed,retrying', from: '2026-11-01T00:00:00Z', limit: '25', cursor: 'abc',
    })
  })

  it('posts replay with and without the confirmation flag', async () => {
    const seen = capture('post', '*/api/v1/events/e1/replay/', { status: 'pending' })
    await events.replayEvent('e1', { confirm: true })
    expect(JSON.parse(seen.body)).toEqual({ confirm: true })
    await events.replayEvent('e1')
    expect(JSON.parse(seen.body)).toEqual({})
  })

  it('uses the contract paths for dashboard, diagnosis and send-test', async () => {
    const summary = capture('get', '*/api/v1/projects/p1/dashboard/summary/')
    await events.getSummary('p1', '7d')
    expect(summary.url.searchParams.get('range')).toBe('7d')
    const series = capture('get', '*/api/v1/projects/p1/dashboard/timeseries/')
    await events.getTimeseries('p1', '24h')
    expect(series.url.searchParams.get('range')).toBe('24h')
    const request = capture('post', '*/api/v1/events/e1/diagnosis/')
    await events.requestDiagnosis('e1')
    expect(request.url.pathname).toBe('/api/v1/events/e1/diagnosis/')
    const fetchOne = capture('get', '*/api/v1/events/e1/diagnosis/')
    await events.getDiagnosis('e1')
    expect(fetchOne.url.pathname).toBe('/api/v1/events/e1/diagnosis/')
    const test = capture('post', '*/api/v1/endpoints/ep1/send-test/', { event_id: 'x' })
    await events.sendTestEvent('ep1')
    expect(test.url.pathname).toBe('/api/v1/endpoints/ep1/send-test/')
  })
})
