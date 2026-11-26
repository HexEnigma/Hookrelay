import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import { Route, Routes } from 'react-router-dom'
import { mockControl, resetMock } from '../api/mock/events'
import { renderWithProviders } from '../test/utils'
import EventsPage from './EventsPage'

function open() {
  return renderWithProviders(
    <Routes>
      <Route path='/app/projects/:projectId/events' element={<EventsPage />} />
    </Routes>,
    { route: '/app/projects/p1/events', session: true },
  )
}

describe('EventsPage', () => {
  beforeEach(() => resetMock())

  it('lists the first page of events with a load-more button', async () => {
    open()
    expect(await screen.findAllByRole('row')).toHaveLength(26) // header + 25 events
    expect(screen.getByRole('button', { name: 'Load more' })).toBeInTheDocument()
  })

  it('filters to failed events from the tab', async () => {
    const user = userEvent.setup()
    open()
    await screen.findAllByRole('row')
    await user.click(screen.getByRole('button', { name: /^Failed/ }))
    await waitFor(() => {
      const rows = screen.getAllByRole('row').slice(1)
      expect(rows).toHaveLength(6)
      rows.forEach((row) => expect(within(row).getByText('Failed')).toBeInTheDocument())
    })
  })

  it('shows a clear empty state when a search matches nothing, and clears the filters', async () => {
    const user = userEvent.setup()
    open()
    await screen.findAllByRole('row')
    await user.type(screen.getByLabelText('Search'), 'zzzz-no-match')
    expect(await screen.findByText('No events match your filters')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Clear filters' }))
    expect((await screen.findAllByRole('row')).length).toBeGreaterThan(5)
  })

  it('shows an error state and recovers on retry', async () => {
    const user = userEvent.setup()
    mockControl.setFail(true)
    open()
    expect(await screen.findByRole('alert')).toHaveTextContent('Simulated server failure')
    mockControl.setFail(false)
    await user.click(screen.getByRole('button', { name: 'Retry' }))
    expect((await screen.findAllByRole('row')).length).toBeGreaterThan(5)
  })
})
