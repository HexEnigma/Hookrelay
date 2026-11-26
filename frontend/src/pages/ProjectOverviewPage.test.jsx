import { screen } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { beforeEach, describe, expect, it } from 'vitest'
import { Route, Routes } from 'react-router-dom'
import { resetMock } from '../api/mock/events'
import { server } from '../test/server'
import { renderWithProviders } from '../test/utils'
import ProjectOverviewPage from './ProjectOverviewPage'

describe('ProjectOverviewPage', () => {
  beforeEach(() => resetMock())

  it('shows the key metrics, the needs-attention list and the range switch', async () => {
    server.use(
      http.get('*/api/v1/projects/p1/', () =>
        HttpResponse.json({
          id: 'p1', name: 'my-shop', description: '', retention_days: 30,
          created_at: '2026-11-01T00:00:00Z', updated_at: '2026-11-01T00:00:00Z',
          endpoint_count: 2, events_24h: 0, failed_24h: 0,
        }),
      ),
    )
    renderWithProviders(
      <Routes>
        <Route path='/app/projects/:projectId' element={<ProjectOverviewPage />} />
      </Routes>,
      { route: '/app/projects/p1', session: true },
    )
    expect(await screen.findByRole('heading', { name: 'my-shop' })).toBeInTheDocument()
    expect(await screen.findByText('Success rate')).toBeInTheDocument()
    expect(await screen.findByRole('heading', { name: 'Needs attention' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: '7 days' })).toBeInTheDocument()
  })
})
