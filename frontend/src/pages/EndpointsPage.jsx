import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Plug } from 'lucide-react'
import Button from '../components/ui/Button'
import Dialog from '../components/ui/Dialog'
import { Input, Select } from '../components/ui/Input'
import SecretReveal from '../components/ui/SecretReveal'
import Skeleton from '../components/ui/Skeleton'
import StatusBadge from '../components/ui/StatusBadge'
import { EmptyState, ErrorState } from '../components/ui/States'
import { useToast } from '../context/ToastContext'
import { useCreateEndpoint, useEndpoints } from '../hooks/queries'
import { MODE_OPTIONS, PROVIDER_LABELS, hostOf, needsInboundSecret } from '../lib/endpoints'
import { applyServerErrors } from '../lib/forms'

const FIELDS = ['name', 'provider', 'verification_mode', 'inbound_secret', 'destination_url']

function CreateEndpointDialog({ projectId, open, onClose, onCreated }) {
  const toast = useToast()
  const create = useCreateEndpoint(projectId)
  const {
    register,
    handleSubmit,
    setError,
    setValue,
    reset,
    watch,
    formState: { errors },
  } = useForm({
    defaultValues: {
      name: '',
      provider: 'github',
      verification_mode: 'github',
      inbound_secret: '',
      destination_url: '',
    },
  })
  const provider = watch('provider')
  const mode = watch('verification_mode')

  // When the provider changes, pick that provider's default verification mode.
  useEffect(() => {
    setValue('verification_mode', MODE_OPTIONS[provider][0][0])
  }, [provider, setValue])

  async function onSubmit(values) {
    const body = {
      name: values.name,
      provider: values.provider,
      verification_mode: values.verification_mode,
      destination_url: values.destination_url,
    }
    if (needsInboundSecret(values.verification_mode)) body.inbound_secret = values.inbound_secret
    try {
      const created = await create.mutateAsync(body)
      toast.success('Endpoint created')
      reset()
      onClose()
      onCreated(created)
    } catch (error) {
      if (!applyServerErrors(error, setError, FIELDS)) toast.error(error.message)
    }
  }

  return (
    <Dialog open={open} onClose={onClose} title='New endpoint'>
      <form onSubmit={handleSubmit(onSubmit)} noValidate className='space-y-4'>
        <Input label='Name' error={errors.name?.message} {...register('name', { required: 'Name is required.' })} />
        <Select label='Webhook provider' error={errors.provider?.message} {...register('provider')}>
          {Object.entries(PROVIDER_LABELS).map(([value, label]) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </Select>
        <Select label='Verify incoming requests with' error={errors.verification_mode?.message} {...register('verification_mode')}>
          {MODE_OPTIONS[provider].map(([value, label]) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </Select>
        {needsInboundSecret(mode) && (
          <Input
            label='Signing secret'
            type='password'
            autoComplete='off'
            hint='The secret you configure at the provider (for GitHub: the webhook Secret). It is stored encrypted.'
            error={errors.inbound_secret?.message}
            {...register('inbound_secret', { required: 'The signing secret is required for this mode.' })}
          />
        )}
        <Input
          label='Destination URL'
          type='url'
          placeholder='https://your-app.example.com/webhooks'
          hint='Where HookRelay delivers events. Must be a public https address.'
          error={errors.destination_url?.message}
          {...register('destination_url', { required: 'Destination URL is required.' })}
        />
        <div className='flex justify-end gap-2 pt-2'>
          <Button variant='secondary' onClick={onClose}>Cancel</Button>
          <Button type='submit' loading={create.isPending}>Create endpoint</Button>
        </div>
      </form>
    </Dialog>
  )
}

export default function EndpointsPage() {
  const { projectId } = useParams()
  const navigate = useNavigate()
  const { data, isPending, error, refetch } = useEndpoints(projectId)
  const [creating, setCreating] = useState(false)
  const [created, setCreated] = useState(null)

  function closeSecrets() {
    const target = created
    setCreated(null)
    if (target) navigate('/app/projects/' + projectId + '/endpoints/' + target.id)
  }

  return (
    <div>
      <div className='flex flex-wrap items-center justify-between gap-3'>
        <div>
          <h1 className='text-2xl font-semibold'>Endpoints</h1>
          <p className='mt-1 text-sm text-muted'>One webhook source per endpoint, routed to one destination.</p>
        </div>
        <Button onClick={() => setCreating(true)}>New endpoint</Button>
      </div>

      <div className='mt-6'>
        {isPending && <Skeleton className='h-40' />}
        {error && <ErrorState error={error} onRetry={refetch} title='Could not load endpoints' />}
        {data && data.length === 0 && (
          <EmptyState
            title='No endpoints yet'
            icon={Plug}
            message='An endpoint gives you a unique webhook URL and tells HookRelay where to deliver the events it receives.'
            action={<Button onClick={() => setCreating(true)}>Create your first endpoint</Button>}
          />
        )}
        {data && data.length > 0 && (
          <div className='overflow-x-auto rounded-xl border border-line'>
            <table className='w-full min-w-[40rem] text-left text-sm'>
              <caption className='sr-only'>Webhook endpoints in this project</caption>
              <thead className='border-b border-line bg-surface text-xs uppercase tracking-wide text-muted'>
                <tr>
                  <th scope='col' className='px-4 py-3 font-medium'>Name</th>
                  <th scope='col' className='px-4 py-3 font-medium'>Provider</th>
                  <th scope='col' className='px-4 py-3 font-medium'>Verification</th>
                  <th scope='col' className='px-4 py-3 font-medium'>Destination</th>
                  <th scope='col' className='px-4 py-3 font-medium'>Status</th>
                </tr>
              </thead>
              <tbody className='bg-surface'>
                {data.map((endpoint) => (
                  <tr key={endpoint.id} className='border-t border-line transition-colors hover:bg-surface-2/40'>
                    <td className='px-4 py-3'>
                      <Link
                        to={'/app/projects/' + projectId + '/endpoints/' + endpoint.id}
                        className='font-medium text-accent hover:underline'
                      >
                        {endpoint.name}
                      </Link>
                    </td>
                    <td className='px-4 py-3 text-muted'>{PROVIDER_LABELS[endpoint.provider]}</td>
                    <td className='px-4 py-3'>
                      <StatusBadge status={endpoint.verification_mode === 'none' ? 'unverified' : 'verified'} />
                    </td>
                    <td className='px-4 py-3 font-mono text-xs text-muted'>{hostOf(endpoint.destination_url)}</td>
                    <td className='px-4 py-3'>
                      <span className='inline-flex items-center gap-1.5 text-sm'>
                        <span className={'h-1.5 w-1.5 rounded-full ' + (endpoint.is_active ? 'bg-success' : 'bg-neutral')}></span>
                        {endpoint.is_active ? 'Active' : 'Inactive'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <CreateEndpointDialog projectId={projectId} open={creating} onClose={() => setCreating(false)} onCreated={setCreated} />
      <Dialog open={Boolean(created)} onClose={closeSecrets} title='Endpoint created: save your secrets'>
        {created && <SecretReveal secrets={created.secrets} />}
        <div className='mt-6 flex justify-end'>
          <Button onClick={closeSecrets}>I have copied them</Button>
        </div>
      </Dialog>
    </div>
  )
}
