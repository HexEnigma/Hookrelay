import { formatDateTime, formatDuration } from '../../lib/format'

const OUTCOME = {
  success: ['Success', 'text-success'],
  http_error: ['HTTP error', 'text-danger'],
  timeout: ['Timeout', 'text-danger'],
  connection_error: ['Connection error', 'text-danger'],
  tls_error: ['TLS error', 'text-danger'],
  blocked: ['Blocked', 'text-danger'],
}

export default function AttemptTimeline({ attempts }) {
  if (attempts.length === 0) {
    return <p className='text-sm text-muted'>No delivery attempts yet.</p>
  }
  const ordered = [...attempts].sort((a, b) => b.attempt_number - a.attempt_number)
  return (
    <ol className='divide-y divide-line rounded-xl border border-line bg-surface'>
      {ordered.map((attempt) => {
        const [label, tone] = OUTCOME[attempt.outcome] || [attempt.outcome, 'text-muted']
        const headers = Object.entries(attempt.response_headers || {})
        return (
          <li key={attempt.id}>
            <details>
              <summary className='flex cursor-pointer flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 text-sm'>
                <span className='font-mono'>#{attempt.attempt_number}</span>
                <span className={tone}>{label}</span>
                <span className='font-mono'>{attempt.status_code === null ? '-' : attempt.status_code}</span>
                <span className='text-muted'>{formatDuration(attempt.duration_ms)}</span>
                <span className='text-muted'>{formatDateTime(attempt.started_at)}</span>
                {attempt.trigger !== 'auto' && (
                  <span className='rounded-full border border-line px-2 text-xs'>{attempt.trigger}</span>
                )}
              </summary>
              <div className='space-y-2 px-4 pb-4 text-sm'>
                {attempt.error_message && <p className='text-danger'>{attempt.error_message}</p>}
                <p className='text-muted'>
                  Destination <span className='font-mono'>{attempt.destination_host}</span>
                  {attempt.outcome !== 'success' && (attempt.retryable ? ' ? retryable failure' : ' ? not retried')}
                </p>
                {headers.length > 0 && (
                  <dl className='font-mono text-xs'>
                    {headers.map(([name, value]) => (
                      <div key={name} className='flex gap-2'>
                        <dt className='text-muted'>{name}:</dt>
                        <dd>{value}</dd>
                      </div>
                    ))}
                  </dl>
                )}
                {attempt.response_snippet && (
                  <pre className='max-h-48 overflow-auto rounded-lg border border-line bg-bg p-3 font-mono text-xs'><code>{attempt.response_snippet}</code></pre>
                )}
              </div>
            </details>
          </li>
        )
      })}
    </ol>
  )
}
