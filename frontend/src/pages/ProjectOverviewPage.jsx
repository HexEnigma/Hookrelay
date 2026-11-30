import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { StatusBadge } from '../components/events/StatusBadge'
import Skeleton from '../components/ui/Skeleton'
import StaleNotice from '../components/ui/StaleNotice'
import { EmptyState, ErrorState } from '../components/ui/States'
import { useProject, useRecentEvents, useSummary, useTimeseries } from '../hooks/queries'
import { formatDuration, timeAgo } from '../lib/format'

const RANGES = [['24h', '24 hours'], ['7d', '7 days'], ['30d', '30 days']]

function KpiCard({ label, value, tone = '' }) {
  return (
    <div className='rounded-xl border border-line bg-surface p-4'>
      <p className='text-sm text-muted'>{label}</p>
      <p className={'mt-1 font-mono text-2xl font-semibold ' + tone}>{value}</p>
    </div>
  )
}

function tickLabel(iso, range) {
  const date = new Date(iso)
  if (range === '24h') return date.getHours() + ':00'
  return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
}

function ActivityChart({ points, range }) {
  const data = points.map((point) => ({
    label: tickLabel(point.t, range),
    delivered: point.delivered,
    failed: point.failed,
    other: Math.max(point.received - point.delivered - point.failed, 0),
  }))
  return (
    <div>
      <div className='h-64 w-full' role='img' aria-label='Stacked bar chart of events received per period, split into delivered, failed and other'>
        <ResponsiveContainer width='100%' height='100%'>
          <BarChart data={data} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
            <CartesianGrid stroke='var(--color-line)' vertical={false} />
            <XAxis dataKey='label' stroke='var(--color-muted)' tick={{ fontSize: 11 }} interval='preserveStartEnd' />
            <YAxis allowDecimals={false} stroke='var(--color-muted)' tick={{ fontSize: 11 }} />
            <Tooltip contentStyle={{ background: 'var(--color-surface)', border: '1px solid var(--color-line)' }} />
            <Bar dataKey='delivered' stackId='a' name='Delivered' fill='var(--color-success)' />
            <Bar dataKey='failed' stackId='a' name='Failed' fill='var(--color-danger)' />
            <Bar dataKey='other' stackId='a' name='Other' fill='var(--color-neutral)' />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <details className='mt-2 text-sm'>
        <summary className='cursor-pointer text-muted'>View chart data as a table</summary>
        <div className='mt-2 max-h-64 overflow-auto'>
          <table className='w-full text-left text-xs'>
            <caption className='sr-only'>Events per period</caption>
            <thead className='text-muted'>
              <tr>
                <th scope='col' className='py-1 pr-4'>Period</th>
                <th scope='col' className='py-1 pr-4'>Delivered</th>
                <th scope='col' className='py-1 pr-4'>Failed</th>
                <th scope='col' className='py-1'>Other</th>
              </tr>
            </thead>
            <tbody>
              {data.map((row, index) => (
                <tr key={index} className='border-t border-line'>
                  <th scope='row' className='py-1 pr-4 font-normal'>{row.label}</th>
                  <td className='py-1 pr-4'>{row.delivered}</td>
                  <td className='py-1 pr-4'>{row.failed}</td>
                  <td className='py-1'>{row.other}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  )
}

export default function ProjectOverviewPage() {
  const { projectId } = useParams()
  const [range, setRange] = useState('24h')
  const project = useProject(projectId)
  const summary = useSummary(projectId, range)
  const series = useTimeseries(projectId, range)
  const recent = useRecentEvents(projectId)
  const base = '/app/projects/' + projectId

  if (project.error) return <ErrorState error={project.error} onRetry={project.refetch} title='Could not load this project' />

  const stats = summary.data
  const noEvents = stats && stats.total === 0 && recent.data && recent.data.results.length === 0

  return (
    <div className='space-y-8'>
      <div className='flex flex-wrap items-center justify-between gap-3'>
        <div>
          {project.data ? <h1 className='text-2xl font-semibold'>{project.data.name}</h1> : <Skeleton className='h-8 w-48' />}
          {project.data && project.data.description && <p className='mt-1 text-sm text-muted'>{project.data.description}</p>}
        </div>
        <div role='group' aria-label='Time range' className='flex gap-1'>
          {RANGES.map(([value, label]) => (
            <button
              key={value}
              type='button'
              aria-pressed={range === value}
              onClick={() => setRange(value)}
              className={'rounded-lg px-3 py-2 text-sm ' + (range === value ? 'bg-surface-2 text-accent' : 'text-muted hover:text-fg')}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {summary.error && !summary.data && <ErrorState error={summary.error} onRetry={summary.refetch} title='Could not load metrics' />}
      {(summary.error && summary.data) && <StaleNotice onRetry={summary.refetch} />}
      {summary.isPending && (
        <div className='grid gap-4 sm:grid-cols-2 lg:grid-cols-5'>
          {[1, 2, 3, 4, 5].map((n) => <Skeleton key={n} className='h-24' />)}
        </div>
      )}

      {noEvents && (
        <EmptyState
          title='Send your first event'
          message='Nothing has been received in this project yet. Create an endpoint, point your webhook provider at its URL, or send a test event.'
          action={<Link to={base + '/endpoints'} className='rounded-lg bg-accent px-4 py-2 text-sm font-medium text-bg'>Go to endpoints</Link>}
        />
      )}

      {stats && !noEvents && (
        <>
          <section aria-label='Key metrics'>
            <div className='grid gap-4 sm:grid-cols-2 lg:grid-cols-5'>
              <KpiCard label='Total events' value={stats.total} />
              <KpiCard label='Delivered' value={stats.delivered} tone='text-success' />
              <KpiCard label='Failed' value={stats.failed} tone={stats.failed > 0 ? 'text-danger' : ''} />
              <KpiCard label='Retrying' value={stats.retrying} tone={stats.retrying > 0 ? 'text-warning' : ''} />
              <KpiCard label='Success rate' value={stats.success_rate === null ? 'n/a' : (stats.success_rate * 100).toFixed(1) + '%'} />
            </div>
            <p className='mt-2 text-xs text-muted'>
              Average delivery time {formatDuration(stats.avg_delivery_ms)}. Rejected requests ({stats.rejected}) and queued events ({stats.pending}) are not part of the success rate.
            </p>
          </section>

          <div className='grid gap-6 lg:grid-cols-3'>
            <section aria-labelledby='activity-heading' className='rounded-xl border border-line bg-surface p-4 lg:col-span-2'>
              <h2 id='activity-heading' className='mb-3 text-lg font-semibold'>Activity</h2>
              {series.isPending && <Skeleton className='h-64' />}
              {series.error && !series.data && <ErrorState error={series.error} onRetry={series.refetch} title='Could not load the chart' />}
              {series.data && <ActivityChart points={series.data.points} range={range} />}
            </section>

            <section aria-labelledby='attention-heading' className='rounded-xl border border-line bg-surface p-4'>
              <h2 id='attention-heading' className='mb-3 text-lg font-semibold'>Needs attention</h2>
              {stats.recent_failed.length === 0 ? (
                <p className='text-sm text-muted'>No failed events in this period.</p>
              ) : (
                <ul className='space-y-3'>
                  {stats.recent_failed.map((event) => (
                    <li key={event.id} className='flex items-center justify-between gap-2 text-sm'>
                      <Link to={base + '/events/' + event.id} className='truncate font-mono text-accent'>{event.event_type || 'event'}</Link>
                      <span className='flex shrink-0 items-center gap-2'>
                        <StatusBadge status={event.status} />
                        <span className='text-xs text-muted'>{timeAgo(event.received_at)}</span>
                      </span>
                    </li>
                  ))}
                </ul>
              )}
              <Link to={base + '/events?tab=failed'} className='mt-4 inline-block text-sm text-accent'>View all failed events</Link>
            </section>
          </div>
        </>
      )}

      {recent.data && recent.data.results.length > 0 && (
        <section aria-labelledby='recent-heading'>
          <div className='mb-3 flex items-center justify-between'>
            <h2 id='recent-heading' className='text-lg font-semibold'>Recent events</h2>
            <Link to={base + '/events'} className='text-sm text-accent'>View all events</Link>
          </div>
          <div className='overflow-x-auto rounded-xl border border-line'>
            <table className='w-full min-w-[32rem] text-left text-sm'>
              <caption className='sr-only'>The ten most recent events</caption>
              <tbody>
                {recent.data.results.map((event) => (
                  <tr key={event.id} className='border-t border-line first:border-t-0'>
                    <td className='px-4 py-3'><StatusBadge status={event.status} /></td>
                    <td className='px-4 py-3'><Link to={base + '/events/' + event.id} className='font-mono text-accent'>{event.event_type || 'event'}</Link></td>
                    <td className='px-4 py-3 text-muted'>{event.endpoint_name}</td>
                    <td className='px-4 py-3 text-muted'>{timeAgo(event.received_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
      {recent.error && !recent.data && <ErrorState error={recent.error} onRetry={recent.refetch} title='Could not load recent events' />}
    </div>
  )
}
