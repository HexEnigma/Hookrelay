import { render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App.jsx'

describe('App smoke page', () => {
  beforeEach(() => {
    globalThis.fetch = vi.fn(() =>
      Promise.resolve({
        ok: true,
        json: () => Promise.resolve({ status: 'ok', database: 'ok', queue: 'ok' }),
      }),
    )
  })

  it('shows the product name and the backend status', async () => {
    render(<App />)
    expect(screen.getByRole('heading', { name: /hookrelay/i })).toBeInTheDocument()
    expect(await screen.findByText(/database: ok/i)).toBeInTheDocument()
  })
})
