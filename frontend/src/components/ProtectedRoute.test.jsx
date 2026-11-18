import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { Route, Routes } from 'react-router-dom'
import { renderWithProviders } from '../test/utils'
import ProtectedRoute from './ProtectedRoute'

function Tree() {
  return (
    <Routes>
      <Route path='/login' element={<p>Login screen</p>} />
      <Route path='/app' element={<ProtectedRoute />}>
        <Route index element={<p>Secret content</p>} />
      </Route>
    </Routes>
  )
}

describe('ProtectedRoute', () => {
  it('redirects anonymous visitors to the login page', async () => {
    renderWithProviders(<Tree />, { route: '/app', session: false })
    expect(await screen.findByText('Login screen')).toBeInTheDocument()
    expect(screen.queryByText('Secret content')).not.toBeInTheDocument()
  })

  it('shows the page when a session can be restored', async () => {
    renderWithProviders(<Tree />, { route: '/app', session: true })
    expect(await screen.findByText('Secret content')).toBeInTheDocument()
  })
})
