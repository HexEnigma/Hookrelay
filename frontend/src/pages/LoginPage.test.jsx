import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import { Route, Routes } from 'react-router-dom'
import { server } from '../test/server'
import { apiError, renderWithProviders } from '../test/utils'
import LoginPage from './LoginPage'

function Tree() {
  return (
    <Routes>
      <Route path='/login' element={<LoginPage />} />
      <Route path='/app' element={<p>Projects page</p>} />
    </Routes>
  )
}

async function fillAndSubmit(user) {
  await user.type(await screen.findByLabelText('Email'), 'me@example.com')
  await user.type(screen.getByLabelText('Password'), 'a-long-password-123')
  await user.click(screen.getByRole('button', { name: /log in/i }))
}

describe('LoginPage', () => {
  it('shows validation messages for empty fields', async () => {
    const user = userEvent.setup()
    renderWithProviders(<Tree />, { route: '/login' })
    await user.click(await screen.findByRole('button', { name: /log in/i }))
    expect(await screen.findByText('Email is required.')).toBeInTheDocument()
    expect(screen.getByText('Password is required.')).toBeInTheDocument()
  })

  it('shows the server message when the credentials are wrong', async () => {
    const user = userEvent.setup()
    server.use(http.post('*/api/v1/auth/login/', () => apiError('unauthenticated', 'Invalid email or password.', 401)))
    renderWithProviders(<Tree />, { route: '/login' })
    await fillAndSubmit(user)
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid email or password.')
  })

  it('goes to the app after a successful login', async () => {
    const user = userEvent.setup()
    server.use(
      http.post('*/api/v1/auth/login/', () =>
        HttpResponse.json({
          user: { id: 'u1', email: 'me@example.com', display_name: 'Me', created_at: '2026-11-01T00:00:00Z' },
          access: 'token',
        }),
      ),
    )
    renderWithProviders(<Tree />, { route: '/login' })
    await fillAndSubmit(user)
    expect(await screen.findByText('Projects page')).toBeInTheDocument()
  })
})
