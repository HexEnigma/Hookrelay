import Button from './ui/Button'
import Skeleton from './ui/Skeleton'
import { EmptyState, ErrorState } from './ui/States'
import { useAuditLog } from '../hooks/queries'
import { formatDateTime } from '../lib/format'

function details(metadata) {
  return Object.entries(metadata || {})
    .map(([key, value]) => key + ': ' + (Array.isArray(value) ? value.join(', ') : String(value)))
    .join(' \u00b7 ')
}

export default function AuditLog({ projectId }) {
  const { data, isPending, error, refetch, fetchNextPage, hasNextPage, isFetchingNextPage } = useAuditLog(projectId)
  const rows = data ? data.pages.flatMap((page) => page.results) : []

  return (
    <section aria-labelledby='audit-heading'>
      <h2 id='audit-heading' className='mb-1 text-lg font-semibold'>Activity log</h2>
      <p className='mb-3 text-sm text-muted'>Important actions in this project. Secret values are never recorded.</p>
      {isPending && <Skeleton className='h-32' />}
      {error && !data && <ErrorState error={error} onRetry={refetch} title='Could not load the activity log' />}
      {data && rows.length === 0 && <EmptyState title='Nothing recorded yet' />}
      {rows.length > 0 && (
        <div className='overflow-x-auto rounded-xl border border-line'>
          <table className='w-full min-w-[36rem] text-left text-sm'>
            <caption className='sr-only'>Activity log, newest first</caption>
            <thead className='bg-surface text-muted'>
              <tr>
                {['When', 'Who', 'Action', 'Details'].map((name) => (
                  <th key={name} scope='col' className='px-4 py-2 font-medium'>{name}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id} className='border-t border-line'>
                  <td className='whitespace-nowrap px-4 py-2 text-muted'>{formatDateTime(row.created_at)}</td>
                  <td className='px-4 py-2'>{row.actor_email || 'removed user'}</td>
                  <td className='px-4 py-2 font-mono text-xs'>{row.action}</td>
                  <td className='px-4 py-2 text-xs text-muted'>{details(row.metadata)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {hasNextPage && (
        <div className='mt-3'>
          <Button variant='secondary' onClick={() => fetchNextPage()} loading={isFetchingNextPage}>Load more</Button>
        </div>
      )}
    </section>
  )
}
