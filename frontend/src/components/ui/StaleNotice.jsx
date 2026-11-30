export default function StaleNotice({ onRetry }) {
  return (
    <p role='status' className='rounded-lg border border-warning/40 bg-warning/5 px-3 py-2 text-sm text-warning'>
      Live updates are paused because the last refresh failed.{' '}
      <button type='button' onClick={onRetry} className='underline'>Retry now</button>
    </p>
  )
}
