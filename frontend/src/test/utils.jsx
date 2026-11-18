import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { MemoryRouter } from 'react-router-dom'
import { AuthProvider } from '../context/AuthContext'
import { ToastProvider } from '../context/ToastContext'
import { tokenStore } from '../api/client'
import { server } from './server'

export const apiError = (code, message, status) =>
  HttpResponse.json({ error: { code, message, fields: {}, request_id: 'test' } }, { status })

export function renderWithProviders(ui, { route = '/', session = false } = {}) {
  tokenStore.clear()
  server.use(
    http.post('*/api/v1/auth/refresh/', () =>
      session ? HttpResponse.json({ access: 'token' }) : apiError('unauthenticated', 'Session expired.', 401),
    ),
    http.get('*/api/v1/auth/me/', () =>
      HttpResponse.json({ id: 'u1', email: 'me@example.com', display_name: 'Me', created_at: '2026-11-01T00:00:00Z' }),
    ),
  )
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={[route]}>{ui}</MemoryRouter>
        </AuthProvider>
      </ToastProvider>
    </QueryClientProvider>,
  )
}
