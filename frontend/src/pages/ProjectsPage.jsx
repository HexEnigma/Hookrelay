import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate } from 'react-router-dom'
import { FolderPlus } from 'lucide-react'
import Button from '../components/ui/Button'
import Dialog from '../components/ui/Dialog'
import { Input } from '../components/ui/Input'
import Skeleton from '../components/ui/Skeleton'
import { EmptyState, ErrorState } from '../components/ui/States'
import { useToast } from '../context/ToastContext'
import { useCreateProject, useProjects } from '../hooks/queries'
import { applyServerErrors } from '../lib/forms'

function CreateProjectDialog({ open, onClose }) {
  const navigate = useNavigate()
  const toast = useToast()
  const createProject = useCreateProject()
  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors },
  } = useForm({ defaultValues: { name: '', description: '', retention_days: 30 } })

  async function onSubmit(values) {
    try {
      const project = await createProject.mutateAsync({
        ...values,
        retention_days: Number(values.retention_days),
      })
      toast.success('Project created')
      reset()
      onClose()
      navigate('/app/projects/' + project.id + '/endpoints')
    } catch (error) {
      if (!applyServerErrors(error, setError, ['name', 'description', 'retention_days'])) {
        toast.error(error.message)
      }
    }
  }

  return (
    <Dialog open={open} onClose={onClose} title='New project'>
      <form onSubmit={handleSubmit(onSubmit)} noValidate className='space-y-4'>
        <Input
          label='Name'
          error={errors.name?.message}
          {...register('name', {
            required: 'Name is required.',
            maxLength: { value: 80, message: 'Use at most 80 characters.' },
          })}
        />
        <Input label='Description (optional)' error={errors.description?.message} {...register('description')} />
        <Input
          label='Keep events for (days)'
          type='number'
          hint='Events older than this are deleted automatically. 1 to 90 days.'
          error={errors.retention_days?.message}
          {...register('retention_days', {
            min: { value: 1, message: 'Must be at least 1.' },
            max: { value: 90, message: 'Must be at most 90.' },
          })}
        />
        <div className='flex justify-end gap-2 pt-2'>
          <Button variant='secondary' onClick={onClose}>Cancel</Button>
          <Button type='submit' loading={createProject.isPending}>Create project</Button>
        </div>
      </form>
    </Dialog>
  )
}

export default function ProjectsPage() {
  const { data, isPending, error, refetch } = useProjects()
  const [search, setSearch] = useState('')
  const [creating, setCreating] = useState(false)

  const term = search.trim().toLowerCase()
  const projects = (data || []).filter((project) => project.name.toLowerCase().includes(term))

  return (
    <div>
      <div className='flex flex-wrap items-center justify-between gap-3'>
        <div>
          <h1 className='text-2xl font-semibold'>Projects</h1>
          <p className='mt-1 text-sm text-muted'>Each project holds a set of webhook endpoints.</p>
        </div>
        <Button onClick={() => setCreating(true)}>New project</Button>
      </div>

      {data && data.length > 0 && (
        <Input
          label='Search projects'
          type='search'
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          className='mt-6 max-w-xs'
        />
      )}

      <div className='mt-6'>
        {isPending && (
          <div className='grid gap-4 sm:grid-cols-2 lg:grid-cols-3'>
            <Skeleton className='h-32' />
            <Skeleton className='h-32' />
            <Skeleton className='h-32' />
          </div>
        )}
        {error && <ErrorState error={error} onRetry={refetch} title='Could not load your projects' />}
        {data && data.length === 0 && (
          <EmptyState
            title='No projects yet'
            icon={FolderPlus}
            message='A project holds the webhook endpoints for one application. Create one to get your first webhook URL.'
            action={<Button onClick={() => setCreating(true)}>Create your first project</Button>}
          />
        )}
        {data && data.length > 0 && projects.length === 0 && (
          <EmptyState title='No projects match your search' />
        )}
        {projects.length > 0 && (
          <ul className='grid gap-4 sm:grid-cols-2 lg:grid-cols-3'>
            {projects.map((project) => (
              <li key={project.id}>
                <Link
                  to={'/app/projects/' + project.id}
                  className='block h-full rounded-xl border border-line bg-surface p-5 transition-colors hover:border-accent/60 focus-visible:outline-2 focus-visible:outline-accent'
                >
                  <h2 className='font-semibold'>{project.name}</h2>
                  {project.description && <p className='mt-1 line-clamp-2 text-sm text-muted'>{project.description}</p>}
                  <p className='mt-4 font-mono text-xs text-muted'>
                    {project.endpoint_count} endpoint{project.endpoint_count === 1 ? '' : 's'}
                    <span className='mx-1.5 text-line'>?</span>
                    {project.events_24h} events (24h)
                    <span className='mx-1.5 text-line'>?</span>
                    {project.failed_24h} failed
                  </p>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </div>

      <CreateProjectDialog open={creating} onClose={() => setCreating(false)} />
    </div>
  )
}
