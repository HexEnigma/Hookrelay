import { api, refreshAccessToken, tokenStore } from './client'

const CSRF_HEADER = { 'X-Requested-With': 'HookRelay' }

export async function register({ email, password, display_name }) {
  const data = await api.post('/auth/register/', { email, password, display_name }, { auth: false })
  tokenStore.set(data.access)
  return data.user
}

export async function login({ email, password }) {
  const data = await api.post('/auth/login/', { email, password }, { auth: false })
  tokenStore.set(data.access)
  return data.user
}

// On page load there is no access token in memory, but the refresh cookie may still be valid.
export async function restoreSession() {
  await refreshAccessToken()
  return api.get('/auth/me/')
}

export async function logout() {
  try {
    await api.post('/auth/logout/', undefined, { auth: false, headers: CSRF_HEADER })
  } finally {
    tokenStore.clear()
  }
}

export const updateMe = (body) => api.patch('/auth/me/', body)

export async function changePassword(body) {
  await api.post('/auth/change-password/', body)
  tokenStore.clear() // the server revoked every session
}
