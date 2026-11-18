import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import { server } from '../test/server'
import { renderWithProviders } from '../test/utils'
import ProjectsPage from './ProjectsPage'

const project = (id, name) => ({
  id,
  name,
  description: '',
  retention_days: 30,
  created_at: '2026-11-01T00:00:00Z',
  updated_at: '2026-11-01T00:00:00Z',
  endpoint_count: 2,
  events_24h: 0,
  failed_24h: 0,
})

const listing = (results) => http.get('*/api/v1/projects/', () => HttpResponse.json({ results }))

describe('ProjectsPage', () => {
  it('shows an empty state with a call to action when there are no projects', async () => {
    server.use(listing([]))
    renderWithProviders(<ProjectsPage />, { session: true })
    expect(await screen.findByText('No projects yet')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Create your first project' })).toBeInTheDocument()
  })

  it('lists projects and filters them with the search box', async () => {
    const user = userEvent.setup()
    server.use(listing([project('1', 'my-shop'), project('2', 'portfolio')]))
    renderWithProviders(<ProjectsPage />, { session: true })
    expect(await screen.findByText('my-shop')).toBeInTheDocument()
    expect(screen.getByText('portfolio')).toBeInTheDocument()
    await user.type(screen.getByLabelText('Search projects'), 'shop')
    expect(screen.getByText('my-shop')).toBeInTheDocument()
    expect(screen.queryByText('portfolio')).not.toBeInTheDocument()
  })

  it('shows an error state with a retry button when loading fails', async () => {
    server.use(
      http.get('*/api/v1/projects/', () =>
        HttpResponse.json({ error: { code: 'server_error', message: 'Boom.', fields: {}, request_id: 'r9' } }, { status: 500 }),
      ),
    )
    renderWithProviders(<ProjectsPage />, { session: true })
    expect(await screen.findByRole('alert')).toHaveTextContent('Boom.')
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument()
  })

  it('maps a server validation error onto the name field', async () => {
    const user = userEvent.setup()
    server.use(
      listing([project('1', 'my-shop')]),
      http.post('*/api/v1/projects/', () =>
        HttpResponse.json(
          { error: { code: 'validation_error', message: 'Fix.', fields: { name: ['You already have a project with this name.'] } } },
          { status: 400 },
        ),
      ),
    )
    renderWithProviders(<ProjectsPage />, { session: true })
    await user.click(await screen.findByRole('button', { name: 'New project' }))
    const dialog = await screen.findByRole('dialog')
    await user.type(within(dialog).getByLabelText('Name'), 'my-shop')
    await user.click(within(dialog).getByRole('button', { name: 'Create project' }))
    expect(await within(dialog).findByText('You already have a project with this name.')).toBeInTheDocument()
  })
})
