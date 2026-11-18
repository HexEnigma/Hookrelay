import { http, HttpResponse } from 'msw'
import { beforeEach, describe, expect, it } from 'vitest'
import { server } from '../test/server'
import { ApiError, api, setSessionExpiredHandler, tokenStore } from './client'

const failure = (promise) => promise.then(() => null, (error) => error)
const unauthenticated = () =>
  HttpResponse.json({ error: { code: 'unauthenticated', message: 'Nope.', fields: {} } }, { status: 401 })

describe('api client', () => {
  beforeEach(() => {
    tokenStore.clear()
    setSessionExpiredHandler(() => {})
  })

  it('sends the bearer token when one is stored', async () => {
    tokenStore.set('abc')
    let header = null
    server.use(
      http.get('*/api/v1/projects/', ({ request }) => {
        header = request.headers.get('authorization')
        return HttpResponse.json({ results: [] })
      }),
    )
    await api.get('/projects/')
    expect(header).toBe('Bearer abc')
  })

  it('turns error responses into ApiError with code, message and fields', async () => {
    server.use(
      http.post('*/api/v1/projects/', () =>
        HttpResponse.json(
          { error: { code: 'validation_error', message: 'Fix it.', fields: { name: ['Required.'] }, request_id: 'r1' } },
          { status: 400 },
        ),
      ),
    )
    const error = await failure(api.post('/projects/', {}))
    expect(error).toBeInstanceOf(ApiError)
    expect(error.status).toBe(400)
    expect(error.code).toBe('validation_error')
    expect(error.fields.name).toEqual(['Required.'])
    expect(error.requestId).toBe('r1')
  })

  it('refreshes once on 401 and retries the original request', async () => {
    tokenStore.set('old')
    let calls = 0
    server.use(
      http.get('*/api/v1/projects/', ({ request }) => {
        calls += 1
        return request.headers.get('authorization') === 'Bearer new'
          ? HttpResponse.json({ results: [] })
          : unauthenticated()
      }),
      http.post('*/api/v1/auth/refresh/', () => HttpResponse.json({ access: 'new' })),
    )
    expect(await api.get('/projects/')).toEqual({ results: [] })
    expect(calls).toBe(2)
    expect(tokenStore.get()).toBe('new')
  })

  it('signs the user out when the refresh fails', async () => {
    let expired = false
    setSessionExpiredHandler(() => {
      expired = true
    })
    tokenStore.set('old')
    server.use(
      http.get('*/api/v1/projects/', () => unauthenticated()),
      http.post('*/api/v1/auth/refresh/', () => unauthenticated()),
    )
    const error = await failure(api.get('/projects/'))
    expect(error.status).toBe(401)
    expect(expired).toBe(true)
    expect(tokenStore.get()).toBeNull()
  })

  it('does not try to refresh when auth is disabled (wrong password on login)', async () => {
    let refreshCalls = 0
    server.use(
      http.post('*/api/v1/auth/login/', () => unauthenticated()),
      http.post('*/api/v1/auth/refresh/', () => {
        refreshCalls += 1
        return unauthenticated()
      }),
    )
    await failure(api.post('/auth/login/', {}, { auth: false }))
    expect(refreshCalls).toBe(0)
  })

  it('reports network failures clearly', async () => {
    server.use(http.get('*/api/v1/projects/', () => HttpResponse.error()))
    const error = await failure(api.get('/projects/'))
    expect(error.code).toBe('network_error')
    expect(error.status).toBe(0)
  })
})
