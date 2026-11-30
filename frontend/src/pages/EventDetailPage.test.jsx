import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import { Route, Routes } from 'react-router-dom'
import { getEvent, listEvents, mockControl, resetMock } from '../api/mock/events'
import { renderWithProviders } from '../test/utils'
import EventDetailPage from './EventDetailPage'

async function replayableFailedId() {
  const failed = (await listEvents('p1', { status: 'failed', limit: 100 })).results
  for (const item of failed) {
    const event = await getEvent(item.id)
    const last = event.attempts[event.attempts.length - 1]
    if (last.status_code !== 401 && last.status_code !== 404) return item.id
  }
  throw new Error('no replayable failed event in the mock data')
}

function open(id) {
  return renderWithProviders(
    <Routes>
      <Route path='/app/projects/:projectId/events/:eventId' element={<EventDetailPage />} />
    </Routes>,
    { route: '/app/projects/p1/events/' + id, session: true },
  )
}

describe('EventDetailPage', () => {
  beforeEach(() => resetMock())

  it('shows the attempt timeline, payload and headers of a failed event', async () => {
    open(await replayableFailedId())
    expect(await screen.findByRole('heading', { name: 'Delivery attempts' })).toBeInTheDocument()
    expect(screen.getByText('#1')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Payload' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Headers' })).toBeInTheDocument()
  })

  it('diagnoses a failed event and shows the structured result', async () => {
    const user = userEvent.setup()
    open(await replayableFailedId())
    await user.click(await screen.findByRole('button', { name: 'Diagnose failure' }))
    expect(await screen.findByText('Recommended steps')).toBeInTheDocument()
    expect(screen.getByText(/Confidence:/)).toBeInTheDocument()
  })

  it('replays a failed event after confirmation and shows it delivered', async () => {
    const user = userEvent.setup()
    open(await replayableFailedId())
    await user.click(await screen.findByRole('button', { name: 'Replay' }))
    const dialog = await screen.findByRole('dialog')
    await user.click(within(dialog).getByRole('button', { name: 'Replay event' }))
    expect(await screen.findByText('Replay queued')).toBeInTheDocument()
    expect((await screen.findAllByText('Delivered')).length).toBeGreaterThan(0)
  })

  it('shows an error state with a way back for an unknown event', async () => {
    open('mock_p1_9999')
    expect(await screen.findByRole('alert')).toHaveTextContent('Not found')
    expect(screen.getByRole('link', { name: 'Back to events' })).toBeInTheDocument()
  })

  it('keeps the page, reports the error and restores the status when a replay fails', async () => {
    const user = userEvent.setup()
    open(await replayableFailedId())
    await user.click(await screen.findByRole('button', { name: 'Replay' }))
    const dialog = await screen.findByRole('dialog')
    mockControl.setFail(true)
    await user.click(within(dialog).getByRole('button', { name: 'Replay event' }))
    expect(await screen.findByText('Simulated server failure (mock layer).')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Delivery attempts' })).toBeInTheDocument()
    expect((await screen.findAllByText('Failed')).length).toBeGreaterThan(0)
  })
})
