import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useNavigate, useParams } from 'react-router-dom'
import { Copy, FlaskConical } from 'lucide-react'
import Button from '../components/ui/Button'
import ConfirmDialog from '../components/ui/ConfirmDialog'
import CopyButton from '../components/ui/CopyButton'
import Dialog from '../components/ui/Dialog'
import { Input, Select } from '../components/ui/Input'
import SecretReveal from '../components/ui/SecretReveal'
import Skeleton from '../components/ui/Skeleton'
import { ErrorState } from '../components/ui/States'
import { useToast } from '../context/ToastContext'
import { useDeleteEndpoint, useEndpoint, useRotateSecret, useUpdateEndpoint } from '../hooks/queries'
import { MODE_OPTIONS, PROVIDER_LABELS, needsInboundSecret } from '../lib/endpoints'
import { applyServerErrors } from '../lib/forms'

const FIELDS = [
  'name', 'verification_mode', 'inbound_secret', 'destination_url',
  'destination_header_name', 'destination_header_value', 'timeout_seconds', 'max_attempts',
]

const PYTHON_SNIPPET = `import hmac, hashlib, time

def verify(secret, timestamp, body, signature):
    # timestamp = X-HookRelay-Timestamp, body = raw request bytes, signature = X-HookRelay-Signature
    if abs(time.time() - int(timestamp)) > 300:
        return False
    signed = timestamp.encode() + b'.' + body
    expected = 'v1=' + hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)`

const NODE_SNIPPET = `import crypto from 'node:crypto'

export function verify(secret, timestamp, rawBody, signature) {
  // rawBody must be the exact bytes received (Buffer), not re-serialised JSON
  if (Math.abs(Date.now() / 1000 - Number(timestamp)) > 300) return false
  const signed = Buffer.concat([Buffer.from(timestamp + '.'), rawBody])
  const expected = 'v1=' + crypto.createHmac('sha256', secret).update(signed).digest('hex')
  const a = Buffer.from(expected)
  const b = Buffer.from(signature)
  return a.length === b.length && crypto.timingSafeEqual(a, b)
}`

function SetupInstructions({ provider }) {
  if (provider === 'github') {
    return (
      <ol className='list-decimal space-y-1 pl-5 text-sm text-muted'>
        <li>In your GitHub repository open Settings, then Webhooks, then Add webhook.</li>
        <li>Paste the URL above into Payload URL and set Content type to application/json.</li>
        <li>Enter the same signing secret you gave HookRelay in Secret, choose the events you want, and save.</li>
      </ol>
    )
  }
  if (provider === 'stripe') {
    return (
      <ol className='list-decimal space-y-1 pl-5 text-sm text-muted'>
        <li>In the Stripe Dashboard (test mode) open Developers, then Webhooks, then Add endpoint.</li>
        <li>Paste the URL above as the endpoint URL and choose the events to send.</li>
        <li>Copy the endpoint's signing secret (starts with whsec_) into HookRelay's signing secret field.</li>
      </ol>
    )
  }
  return (
    <ol className='list-decimal space-y-1 pl-5 text-sm text-muted'>
      <li>Send a POST request to the URL above with your payload as the body.</li>
      <li>If verification is on, add the header X-Signature: sha256=HEX where HEX is the HMAC-SHA256 of the raw body with your inbound secret.</li>
      <li>Optionally add X-Event-Id (used to detect duplicates) and X-Event-Type.</li>
    </ol>
  )
}

function CodeSnippet({ title, code }) {
  return (
    <div className='overflow-hidden rounded-lg border border-line bg-surface'>
      <div className='flex items-center justify-between border-b border-line px-3 py-2'>
        <span className='text-xs font-medium text-muted'>{title}</span>
        <CopyButton value={code} label={'Copy ' + title + ' snippet'} />
      </div>
      <pre className='overflow-x-auto p-3 font-mono text-xs leading-relaxed'><code>{code}</code></pre>
    </div>
  )
}

function Toggle({ label, hint, ...rest }) {
  return (
    <label className='flex cursor-pointer items-start gap-3 rounded-lg border border-line bg-surface p-3'>
      <input type='checkbox' className='peer sr-only' {...rest} />
      <span className='relative mt-0.5 h-5 w-9 shrink-0 rounded-full bg-line transition-colors peer-checked:bg-accent after:absolute after:left-0.5 after:top-0.5 after:h-4 after:w-4 after:rounded-full after:bg-white after:transition-transform peer-checked:after:translate-x-4'></span>
      <span className='min-w-0'>
        <span className='block text-sm font-medium'>{label}</span>
        {hint && <span className='mt-0.5 block text-xs text-muted'>{hint}</span>}
      </span>
    </label>
  )
}

function SettingsForm({ endpoint, onRevealed }) {
  const toast = useToast()
  const update = useUpdateEndpoint()
  const defaults = {
    name: endpoint.name,
    verification_mode: endpoint.verification_mode,
    inbound_secret: '',
    destination_url: endpoint.destination_url,
    destination_header_name: endpoint.destination_header_name,
    destination_header_value: '',
    timeout_seconds: endpoint.timeout_seconds,
    max_attempts: endpoint.max_attempts,
    is_active: endpoint.is_active,
  }
  const {
    register,
    handleSubmit,
    setError,
    reset,
    watch,
    formState: { errors, isDirty },
  } = useForm({ defaultValues: defaults })
  const mode = watch('verification_mode')

  async function onSubmit(values) {
    const body = {
      name: values.name,
      verification_mode: values.verification_mode,
      destination_url: values.destination_url,
      destination_header_name: values.destination_header_name,
      timeout_seconds: Number(values.timeout_seconds),
      max_attempts: Number(values.max_attempts),
      is_active: values.is_active,
    }
    if (values.inbound_secret) body.inbound_secret = values.inbound_secret
    if (values.destination_header_value) body.destination_header_value = values.destination_header_value
    try {
      const saved = await update.mutateAsync({ id: endpoint.id, ...body })
      if (saved.secrets) onRevealed(saved.secrets)
      toast.success('Endpoint saved')
      reset({ ...values, inbound_secret: '', destination_header_value: '' })
    } catch (error) {
      if (!applyServerErrors(error, setError, FIELDS)) toast.error(error.message)
    }
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className='space-y-4'>
      <Input label='Name' error={errors.name?.message} {...register('name', { required: 'Name is required.' })} />

      <Select label='Verify incoming requests with' error={errors.verification_mode?.message} {...register('verification_mode')}>
        {MODE_OPTIONS[endpoint.provider].map(([value, label]) => (
          <option key={value} value={value}>{label}</option>
        ))}
      </Select>
      {mode === 'none' && (
        <p role='note' className='rounded-lg border border-warning/40 bg-warning/5 p-3 text-sm text-warning'>
          Without verification anyone who learns this URL can send events. They will be marked Unverified.
        </p>
      )}
      {needsInboundSecret(mode) && (
        <Input
          label='Signing secret'
          type='password'
          autoComplete='off'
          placeholder={endpoint.has_inbound_secret ? 'Leave blank to keep the current secret' : ''}
          error={errors.inbound_secret?.message}
          {...register('inbound_secret')}
        />
      )}

      <Input
        label='Destination URL'
        type='url'
        hint='Must be a public https address. Private and local addresses are blocked.'
        error={errors.destination_url?.message}
        {...register('destination_url', { required: 'Destination URL is required.' })}
      />
      <div className='grid gap-4 sm:grid-cols-2'>
        <Input
          label='Destination header name (optional)'
          placeholder='Authorization'
          error={errors.destination_header_name?.message}
          {...register('destination_header_name')}
        />
        <Input
          label='Destination header value'
          type='password'
          autoComplete='off'
          placeholder={endpoint.has_destination_header ? 'Leave blank to keep the current value' : ''}
          error={errors.destination_header_value?.message}
          {...register('destination_header_value')}
        />
      </div>
      <div className='grid gap-4 sm:grid-cols-2'>
        <Input
          label='Timeout (seconds)'
          type='number'
          hint='5 to 30'
          error={errors.timeout_seconds?.message}
          {...register('timeout_seconds', { min: { value: 5, message: 'At least 5.' }, max: { value: 30, message: 'At most 30.' } })}
        />
        <Input
          label='Maximum attempts'
          type='number'
          hint='1 to 10'
          error={errors.max_attempts?.message}
          {...register('max_attempts', { min: { value: 1, message: 'At least 1.' }, max: { value: 10, message: 'At most 10.' } })}
        />
      </div>
      <Toggle
        label='Receiving events'
        hint='Inactive endpoints answer 410 Gone.'
        {...register('is_active')}
      />
      <div className='flex justify-end'>
        <Button type='submit' loading={update.isPending} disabled={!isDirty}>Save changes</Button>
      </div>
    </form>
  )
}

export default function EndpointSetupPage() {
  const { projectId, endpointId } = useParams()
  const navigate = useNavigate()
  const toast = useToast()
  const { data: endpoint, isPending, error, refetch } = useEndpoint(endpointId)
  const remove = useDeleteEndpoint(projectId)
  const rotate = useRotateSecret()
  const [revealed, setRevealed] = useState(null)
  const [rotating, setRotating] = useState(null) // 'outbound' | 'inbound' | null
  const [deleting, setDeleting] = useState(false)

  if (isPending) return <Skeleton className='h-64' />
  if (error) return <ErrorState error={error} onRetry={refetch} title='Could not load this endpoint' />

  async function confirmRotate() {
    try {
      const result = await rotate.mutateAsync({ id: endpoint.id, which: rotating })
      setRotating(null)
      setRevealed({ secret: result.secret })
      toast.success('Secret rotated. Copy it now')
    } catch (err) {
      setRotating(null)
      toast.error(err.message)
    }
  }

  async function confirmDelete() {
    try {
      await remove.mutateAsync(endpoint.id)
      toast.success('Endpoint deleted')
      navigate('/app/projects/' + projectId + '/endpoints')
    } catch (err) {
      setDeleting(false)
      toast.error(err.message)
    }
  }

  const isLocal = /\/\/(localhost|127\.0\.0\.1)/.test(endpoint.receive_url)

  return (
    <div className='space-y-10'>
      <div className='flex flex-wrap items-start justify-between gap-3'>
        <div>
          <h1 className='text-2xl font-semibold'>{endpoint.name}</h1>
          <p className='mt-1 text-sm text-muted'>{PROVIDER_LABELS[endpoint.provider]} endpoint</p>
        </div>
        <div className='flex flex-col items-end gap-1'>
          <Button variant='secondary' disabled title='Available once the delivery engine is built'>
            <FlaskConical className='h-4 w-4' aria-hidden='true' />
            Send test event
          </Button>
          <span className='text-xs text-muted'>Available after the delivery engine ships</span>
        </div>
      </div>

      <section aria-labelledby='url-heading'>
        <h2 id='url-heading' className='mb-2 flex items-center gap-2 text-lg font-semibold'>
          <span className='flex h-6 w-6 items-center justify-center rounded-full bg-surface-2 font-mono text-xs text-muted'>1</span>
          Your webhook URL
        </h2>
        <div className='flex items-center gap-2 rounded-lg border border-line bg-surface p-2'>
          <code className='min-w-0 flex-1 break-all px-1 font-mono text-xs'>{endpoint.receive_url}</code>
          <CopyButton value={endpoint.receive_url} label='Copy webhook URL' />
        </div>
        {isLocal && (
          <p role='note' className='mt-2 rounded-lg border border-warning/40 bg-warning/5 p-3 text-sm text-warning'>
            This address only works on your own computer. To receive real events from GitHub, expose your local server with a tunnel and set PUBLIC_BASE_URL in your .env to the tunnel address.
          </p>
        )}
        <div className='mt-3 rounded-lg border border-line bg-surface p-4'>
          <SetupInstructions provider={endpoint.provider} />
        </div>
      </section>

      <section aria-labelledby='settings-heading'>
        <h2 id='settings-heading' className='mb-2 flex items-center gap-2 text-lg font-semibold'>
          <span className='flex h-6 w-6 items-center justify-center rounded-full bg-surface-2 font-mono text-xs text-muted'>2</span>
          Verification and destination
        </h2>
        <SettingsForm endpoint={endpoint} onRevealed={setRevealed} />
      </section>

      <section aria-labelledby='verify-heading'>
        <h2 id='verify-heading' className='mb-2 flex items-center gap-2 text-lg font-semibold'>
          <span className='flex h-6 w-6 items-center justify-center rounded-full bg-surface-2 font-mono text-xs text-muted'>3</span>
          Verify HookRelay in your app
        </h2>
        <p className='mb-3 max-w-3xl text-sm text-muted'>
          Every delivery carries X-HookRelay-Event-Id (use it to de-duplicate), X-HookRelay-Timestamp and X-HookRelay-Signature. Verify the signature with your HookRelay signing secret. It was shown once when you created the endpoint; rotate it if you lost it.
        </p>
        <div className='grid gap-4 lg:grid-cols-2'>
          <CodeSnippet title='Python' code={PYTHON_SNIPPET} />
          <CodeSnippet title='Node.js' code={NODE_SNIPPET} />
        </div>
        <div className='mt-3 flex flex-wrap gap-2'>
          <Button variant='secondary' onClick={() => setRotating('outbound')}>
            Rotate HookRelay signing secret
          </Button>
          {endpoint.verification_mode === 'generic_hmac' && (
            <Button variant='secondary' onClick={() => setRotating('inbound')}>
              Rotate inbound secret
            </Button>
          )}
        </div>
      </section>

      <section aria-labelledby='danger-heading' className='rounded-xl border border-danger/40 bg-danger/5 p-4'>
        <h2 id='danger-heading' className='text-lg font-semibold'>Danger zone</h2>
        <p className='mt-1 text-sm text-muted'>Deleting an endpoint also deletes all of its stored events.</p>
        <Button variant='danger' className='mt-3' onClick={() => setDeleting(true)}>Delete endpoint</Button>
      </section>

      <ConfirmDialog
        open={Boolean(rotating)}
        title='Rotate secret?'
        message='The old secret stops working immediately. Update your application with the new one right after copying it.'
        confirmText='Rotate secret'
        loading={rotate.isPending}
        onConfirm={confirmRotate}
        onClose={() => setRotating(null)}
      />
      <ConfirmDialog
        open={deleting}
        title='Delete this endpoint?'
        message='This permanently removes the endpoint and its events. This cannot be undone.'
        confirmText='Delete endpoint'
        danger
        loading={remove.isPending}
        onConfirm={confirmDelete}
        onClose={() => setDeleting(false)}
      />
      <Dialog open={Boolean(revealed)} onClose={() => setRevealed(null)} title='Save your secret'>
        {revealed && <SecretReveal secrets={revealed} />}
        <div className='mt-6 flex justify-end'>
          <Button onClick={() => setRevealed(null)}>I have copied it</Button>
        </div>
      </Dialog>
    </div>
  )
}
