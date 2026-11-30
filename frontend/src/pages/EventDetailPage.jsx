import { Link, useParams } from 'react-router-dom'
import AttemptTimeline from '../components/events/AttemptTimeline'
import DiagnosisPanel from '../components/events/DiagnosisPanel'
import HeadersTable from '../components/events/HeadersTable'
import PayloadViewer from '../components/events/PayloadViewer'
import ReplayButton from '../components/events/ReplayButton'
import { StatusBadge, VerificationBadge } from '../components/events/StatusBadge'
import Skeleton from '../components/ui/Skeleton'
import StaleNotice from '../components/ui/StaleNotice'
import { ErrorState } from '../components/ui/States'
import { useEvent } from '../hooks/queries'
import { formatBytes, formatDateTime } from '../lib/format'

export default function EventDetailPage() {
  const { projectId, eventId } = useParams()
  const { data: event, isPending, error, refetch } = useEvent(eventId)
  const back = '/app/projects/' + projectId + '/events'

  if (isPending) {
    return (
      <div className='space-y-4'>
        <Skeleton className='h-10 w-1/2' />
        <Skeleton className='h-64' />
      </div>
    )
  }
  if (error && !event) {
    return (
      <div className='space-y-4'>
        <Link to={back} className='text-sm text-accent'>Back to events</Link>
        <ErrorState error={error} onRetry={refetch} title='Could not load this event' />
      </div>
    )
  }

  const facts = [
    ['Received', formatDateTime(event.received_at)],
    ['Endpoint', event.endpoint_name],
    ['Type', event.event_type || '-'],
    ['Source event id', event.source_event_id || '-'],
    ['Size', formatBytes(event.body_size)],
    event.status === 'delivered'
      ? ['Delivered', formatDateTime(event.delivered_at)]
      : ['Next attempt', event.next_attempt_at ? formatDateTime(event.next_attempt_at) : '-'],
  ]

  return (
    <div className='space-y-6'>
      <Link to={back} className='text-sm text-accent'>Back to events</Link>
      {error && <StaleNotice onRetry={refetch} />}

      <div className='flex flex-wrap items-start justify-between gap-3'>
        <div>
          <h1 className='font-mono text-2xl font-semibold'>{event.event_type || 'Event'}</h1>
          <p className='mt-1 break-all font-mono text-xs text-muted'>{event.id}</p>
          <div className='mt-3 flex flex-wrap gap-2'>
            <StatusBadge status={event.status} />
            <VerificationBadge status={event.verification_status} />
          </div>
        </div>
        <ReplayButton event={event} projectId={projectId} />
      </div>

      {event.status === 'rejected' && (
        <p role='note' className='rounded-lg border border-danger/40 bg-danger/5 p-3 text-sm text-danger'>
          This request failed signature verification and was not delivered. Check the signing secret configured on the endpoint and at the provider.
        </p>
      )}

      <dl className='grid gap-x-6 gap-y-3 rounded-xl border border-line bg-surface p-4 text-sm sm:grid-cols-2 lg:grid-cols-3'>
        {facts.map(([label, value]) => (
          <div key={label}>
            <dt className='text-muted'>{label}</dt>
            <dd className='mt-0.5 break-all'>{value}</dd>
          </div>
        ))}
      </dl>

      <div className='grid gap-6 lg:grid-cols-3'>
        <div className='space-y-8 lg:col-span-2'>
          <section aria-labelledby='attempts-heading'>
            <h2 id='attempts-heading' className='mb-2 text-lg font-semibold'>Delivery attempts</h2>
            <AttemptTimeline attempts={event.attempts} />
          </section>
          <section aria-labelledby='payload-heading'>
            <h2 id='payload-heading' className='mb-2 text-lg font-semibold'>Payload</h2>
            <PayloadViewer event={event} />
          </section>
          <section aria-labelledby='headers-heading'>
            <h2 id='headers-heading' className='mb-2 text-lg font-semibold'>Headers</h2>
            <HeadersTable headers={event.headers} />
          </section>
        </div>
        <div>
          <DiagnosisPanel event={event} />
        </div>
      </div>
    </div>
  )
}
