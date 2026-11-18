import CopyButton from './CopyButton'

const LABELS = {
  inbound_secret: 'Inbound signing secret',
  outbound_signing_secret: 'HookRelay signing secret (use it to verify deliveries in your app)',
  secret: 'New secret',
}

export default function SecretReveal({ secrets }) {
  const entries = Object.entries(secrets || {})
  return (
    <div className='space-y-3'>
      <p role='note' className='rounded-lg border border-warning/40 bg-warning/10 p-3 text-sm text-warning'>
        Copy these now. For your security they are shown only once and cannot be retrieved later.
      </p>
      {entries.map(([key, value]) => (
        <div key={key}>
          <p className='mb-1 text-sm font-medium'>{LABELS[key] || key}</p>
          <div className='flex items-center gap-2 rounded-lg border border-line bg-surface-2 p-2'>
            <code className='min-w-0 flex-1 break-all font-mono text-xs'>{value}</code>
            <CopyButton value={value} label={'Copy ' + (LABELS[key] || key)} />
          </div>
        </div>
      ))}
    </div>
  )
}
