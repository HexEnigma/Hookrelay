// The only place in the app that calls fetch for the real API.
// The access token lives in this module's memory: not in localStorage, not in a cookie.

let accessToken = null
let refreshPromise = null
let sessionExpiredHandler = () => {}

export const tokenStore = {
  get: () => accessToken,
  set: (token) => {
    accessToken = token
  },
  clear: () => {
    accessToken = null
  },
}

export const setSessionExpiredHandler = (handler) => {
  sessionExpiredHandler = handler
}

export class ApiError extends Error {
  constructor({ status, code, message, fields = {}, requestId = null }) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.fields = fields
    this.requestId = requestId
  }
}

async function parseBody(response) {
  if (response.status === 204) return null
  const text = await response.text()
  if (!text) return null
  try {
    return JSON.parse(text)
  } catch {
    return null
  }
}

function toApiError(status, data) {
  const error = data && data.error
  return new ApiError({
    status,
    code: (error && error.code) || 'server_error',
    message: (error && error.message) || 'Something went wrong. Please try again.',
    fields: (error && error.fields) || {},
    requestId: (error && error.request_id) || null,
  })
}

async function rawRequest(method, path, { body, headers = {}, auth = true } = {}) {
  const init = {
    method,
    headers: { Accept: 'application/json', ...headers },
    credentials: 'same-origin',
  }
  if (body !== undefined) {
    init.headers['Content-Type'] = 'application/json'
    init.body = JSON.stringify(body)
  }
  if (auth && accessToken) init.headers.Authorization = 'Bearer ' + accessToken

  let response
  try {
    response = await fetch(window.location.origin + '/api/v1' + path, init)
  } catch {
    throw new ApiError({
      status: 0,
      code: 'network_error',
      message: 'Cannot reach the server. Check your connection and try again.',
    })
  }
  const data = await parseBody(response)
  if (!response.ok) throw toApiError(response.status, data)
  return data
}

// All concurrent callers share one refresh request (refresh tokens are single-use).
export function refreshAccessToken() {
  if (!refreshPromise) {
    refreshPromise = rawRequest('POST', '/auth/refresh/', {
      auth: false,
      headers: { 'X-Requested-With': 'HookRelay' },
    })
      .then((data) => {
        accessToken = data.access
        return data.access
      })
      .finally(() => {
        refreshPromise = null
      })
  }
  return refreshPromise
}

export async function request(method, path, options = {}) {
  try {
    return await rawRequest(method, path, options)
  } catch (error) {
    const canRefresh = error instanceof ApiError && error.status === 401 && options.auth !== false
    if (!canRefresh) throw error
    try {
      await refreshAccessToken()
    } catch {
      tokenStore.clear()
      sessionExpiredHandler()
      throw error
    }
    return rawRequest(method, path, options) // retry exactly once with the new token
  }
}

export const api = {
  get: (path, options) => request('GET', path, options),
  post: (path, body, options) => request('POST', path, { ...options, body }),
  patch: (path, body, options) => request('PATCH', path, { ...options, body }),
  delete: (path, options) => request('DELETE', path, options),
}
