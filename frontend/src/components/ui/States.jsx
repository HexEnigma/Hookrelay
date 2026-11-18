import Button from './Button'

export function EmptyState({ title, message, action, icon: Icon }) {
  return (
    <div className='rounded-xl border border-dashed border-line bg-surface px-8 py-10 text-center'>
      {Icon && (
        <div className='mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-surface-2 text-muted'>
          <Icon className='h-6 w-6' aria-hidden='true' />
        </div>
      )}
      <h2 className='text-lg font-semibold'>{title}</h2>
      {message && <p className='mx-auto mt-2 max-w-md text-sm text-muted'>{message}</p>}
      {action && <div className='mt-4 flex justify-center'>{action}</div>}
    </div>
  )
}

export function ErrorState({ error, onRetry, title = 'Something went wrong' }) {
  return (
    <div role='alert' className='rounded-xl border border-danger/40 bg-surface p-6'>
      <h2 className='text-lg font-semibold'>{title}</h2>
      <p className='mt-1 text-sm text-muted'>{(error && error.message) || 'Please try again.'}</p>
      {error && error.requestId && (
        <p className='mt-2 font-mono text-xs text-muted'>Request id: {error.requestId}</p>
      )}
      {onRetry && (
        <Button variant='secondary' onClick={onRetry} className='mt-4'>Retry</Button>
      )}
    </div>
  )
}
