import { useEffect, useMemo, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { StatusBadge, VerificationBadge } from '../components/events/StatusBadge'
import Button from '../components/ui/Button'
import { Input, Select } from '../components/ui/Input'
import Skeleton from '../components/ui/Skeleton'
import StaleNotice from '../components/ui/StaleNotice'
import { EmptyState, ErrorState } from '../components/ui/States'
import { useEventsInfinite, useSummary } from '../hooks/queries'
import { formatDateTime, timeAgo } from '../lib/format'

const TABS = [['all', 'All'], ['failed', 'Failed'], ['retrying', 'Retrying']]
const TAB_STATUS = { all: undefined, failed: 'failed', retrying: 'retrying,in_progress' }
const RANGES = [['', 'All time'], ['24h', 'Last 24 hours'], ['7d', 'Last 7 days'], ['30d', 'Last 30 days']]

export default function EventsPage() {
  const { projectId } = useParams()
  const [params, setParams] = useSearchParams()
  const tab = params.get('tab') || 'all'
  const q = params.get('q') || ''
  const range = params.get('range') || ''
  const endpoint = params.get('endpoint') || ''
  const [search, setSearch] = useState(q)

  function setParam(key, value) {
    setParams(
      (previous) => {
        const next = new URLSearchParams(previous)
        if (value) next.set(key, value)
        else next.delete(key)
        return next
      },
      { replace: true },
    )
  }

  useEffect(() => {
    const timer = setTimeout(() => {
      if (search.trim() !== q) setParam('q', search.trim())
    }, 300)
    return () => clearTimeout(timer)
  }, [search]) // eslint-disable-line react-hooks/exhaustive-deps

  const filters = {
    status: TAB_STATUS[tab],
    endpoint: endpoint || undefined,
    q: q || undefined,
    range: range || undefined,
  }
  const filtered = Boolean(filters.status || filters.endpoint || filters.q || filters.range)

  const { data, isPending, error, refetch, fetchNextPage, hasNextPage, isFetchingNextPage } = useEventsInfinite(projectId, filters)
  const counts = useSummary(projectId, '30d').data
  const rows = data ? data.pages.flatMap((page) => page.results) : []

  const endpointOptions = useMemo(() => {
    const seen = new Map()
    rows.forEach((row) => seen.set(row.endpoint_id, row.endpoint_name))
    if (endpoint && !seen.has(endpoint)) seen.set(endpoint, endpoint)
    return [...seen.entries()]
  }, [rows, endpoint])

  function clearFilters() {
    setSearch('')
    setParams({}, { replace: true })
  }

  const tabCount = { all: null, failed: counts && counts.failed, retrying: counts && counts.retrying }

  return (
    <div>
      <h1 className='text-2xl font-semibold'>Events</h1>

      <div className='mt-4 flex flex-wrap items-end gap-3'>
        <div role='group' aria-label='Event status' className='flex gap-1'>
          {TABS.map(([value, label]) => (
            <button
              key={value}
              type='button'
              aria-pressed={tab === value}
              onClick={() => setParam('tab', value === 'all' ? '' : value)}
              className={'rounded-lg px-3 py-2 text-sm ' + (tab === value ? 'bg-surface-2 text-accent' : 'text-muted hover:text-fg')}
            >
              {label}{tabCount[value] ? ' ' + tabCount[value] : ''}
            </button>
          ))}
        </div>
        <Input
          label='Search'
          type='search'
          placeholder='Type or id'
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          className='w-48'
        />
        <Select label='Endpoint' value={endpoint} onChange={(event) => setParam('endpoint', event.target.value)}>
          <option value=''>All endpoints</option>
          {endpointOptions.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
        </Select>
        <Select label='Date' value={range} onChange={(event) => setParam('range', event.target.value)}>
          {RANGES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </Select>
      </div>

      <div className='mt-6'>
        {isPending && <div className='space-y-2'>{[1, 2, 3, 4, 5].map((n) => <Skeleton key={n} className='h-12' />)}</div>}
        {error && !data && <ErrorState error={error} onRetry={refetch} title='Could not load events' />}
        {error && data && <StaleNotice onRetry={refetch} />}
        {data && rows.length === 0 && (filtered ? (
          <EmptyState title='No events match your filters' action={<Button variant='secondary' onClick={clearFilters}>Clear filters</Button>} />
        ) : (
          <EmptyState
            title='No events yet'
            message='Send a test event from an endpoint page, or point your webhook provider at your endpoint URL.'
            action={<Link to={'/app/projects/' + projectId + '/endpoints'} className='rounded-lg bg-accent px-4 py-2 text-sm font-medium text-bg'>Go to endpoints</Link>}
          />
        ))}
        {rows.length > 0 && (
          <>
            <div className='overflow-x-auto rounded-xl border border-line'>
              <table className='w-full min-w-[44rem] text-left text-sm'>
                <caption className='sr-only'>Received webhook events, newest first</caption>
                <thead className='bg-surface text-muted'>
                  <tr>
                    {['Status', 'Type', 'Endpoint', 'Verification', 'Attempts', 'Received'].map((name) => (
                      <th key={name} scope='col' className='px-4 py-3 font-medium'>{name}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => (
                    <tr key={row.id} className='border-t border-line hover:bg-surface'>
                      <td className='px-4 py-3'><StatusBadge status={row.status} /></td>
                      <td className='px-4 py-3'>
                        <Link to={'/app/projects/' + projectId + '/events/' + row.id} className='font-mono text-accent'>{row.event_type || 'unknown'}</Link>
                      </td>
                      <td className='px-4 py-3'>{row.endpoint_name}</td>
                      <td className='px-4 py-3'><VerificationBadge status={row.verification_status} /></td>
                      <td className='px-4 py-3 font-mono'>{row.attempt_count}</td>
                      <td className='px-4 py-3 text-muted'>
                        <time dateTime={row.received_at} title={formatDateTime(row.received_at)}>{timeAgo(row.received_at)}</time>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {hasNextPage && (
              <div className='mt-4 flex justify-center'>
                <Button variant='secondary' onClick={() => fetchNextPage()} loading={isFetchingNextPage}>Load more</Button>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}
