import { useState } from 'react'
import CopyButton from '../ui/CopyButton'
import { formatBytes } from '../../lib/format'

export default function PayloadViewer({ event }) {
  const [view, setView] = useState('json')
  const hasJson = event.body_json !== null && event.body_json !== undefined

  if (event.status === 'rejected') {
    return <p className='text-sm text-muted'>The body of requests with an invalid signature is not stored.</p>
  }
  const text = view === 'json' && hasJson ? JSON.stringify(event.body_json, null, 2) : event.body_text || ''

  return (
    <div>
      <div className='mb-2 flex items-center justify-between gap-2'>
        <div role='group' aria-label='Payload format' className='flex gap-1'>
          {[['json', 'JSON'], ['raw', 'Raw']].map(([value, label]) => (
            <button
              key={value}
              type='button'
              aria-pressed={view === value}
              onClick={() => setView(value)}
              className={'rounded-lg px-3 py-1 text-sm ' + (view === value ? 'bg-surface-2 text-accent' : 'text-muted hover:text-fg')}
            >
              {label}
            </button>
          ))}
        </div>
        <div className='flex items-center gap-2 text-xs text-muted'>
          {formatBytes(event.body_size)}
          <CopyButton value={text} label='Copy payload' />
        </div>
      </div>
      <pre className='max-h-96 overflow-auto rounded-lg border border-line bg-surface p-3 font-mono text-xs'><code>{text}</code></pre>
      {event.body_truncated && <p className='mt-2 text-xs text-warning'>The payload was truncated for display.</p>}
    </div>
  )
}
