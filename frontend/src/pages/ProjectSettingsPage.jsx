import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useNavigate, useParams } from 'react-router-dom'
import AuditLog from '../components/AuditLog'
import Button from '../components/ui/Button'
import ConfirmDialog from '../components/ui/ConfirmDialog'
import { Input } from '../components/ui/Input'
import Skeleton from '../components/ui/Skeleton'
import { ErrorState } from '../components/ui/States'
import { useToast } from '../context/ToastContext'
import { useDeleteProject, useProject, useUpdateProject } from '../hooks/queries'
import { applyServerErrors } from '../lib/forms'

function ProjectForm({ project }) {
  const toast = useToast()
  const update = useUpdateProject()
  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors, isDirty },
  } = useForm({
    defaultValues: { name: project.name, description: project.description, retention_days: project.retention_days },
  })

  async function onSubmit(values) {
    try {
      await update.mutateAsync({ id: project.id, ...values, retention_days: Number(values.retention_days) })
      toast.success('Project saved')
      reset(values)
    } catch (error) {
      if (!applyServerErrors(error, setError, ['name', 'description', 'retention_days'])) toast.error(error.message)
    }
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className='max-w-lg space-y-4 rounded-xl border border-line bg-surface p-5'>
      <Input label='Name' error={errors.name?.message} {...register('name', { required: 'Name is required.' })} />
      <Input label='Description' error={errors.description?.message} {...register('description')} />
      <Input
        label='Keep events for (days)'
        type='number'
        hint='1 to 90 days. Older events are deleted automatically.'
        error={errors.retention_days?.message}
        {...register('retention_days', { min: { value: 1, message: 'At least 1.' }, max: { value: 90, message: 'At most 90.' } })}
      />
      <div className='flex justify-end'>
        <Button type='submit' loading={update.isPending} disabled={!isDirty}>Save changes</Button>
      </div>
    </form>
  )
}

export default function ProjectSettingsPage() {
  const { projectId } = useParams()
  const navigate = useNavigate()
  const toast = useToast()
  const { data: project, isPending, error, refetch } = useProject(projectId)
  const remove = useDeleteProject()
  const [deleting, setDeleting] = useState(false)
  const [typed, setTyped] = useState('')

  if (isPending) return <Skeleton className='h-48' />
  if (error) return <ErrorState error={error} onRetry={refetch} title='Could not load this project' />

  async function confirmDelete() {
    try {
      await remove.mutateAsync(project.id)
      toast.success('Project deleted')
      navigate('/app')
    } catch (err) {
      setDeleting(false)
      toast.error(err.message)
    }
  }

  return (
    <div className='space-y-10'>
      <div>
        <h1 className='text-2xl font-semibold'>Project settings</h1>
        <p className='mt-1 text-sm text-muted'>{project.name}</p>
      </div>
      <ProjectForm project={project} />
      <AuditLog projectId={project.id} />
      <section aria-labelledby='danger-heading' className='max-w-lg rounded-xl border border-danger/40 bg-danger/5 p-4'>
        <h2 id='danger-heading' className='text-lg font-semibold'>Danger zone</h2>
        <p className='mt-1 text-sm text-muted'>Deleting a project removes its endpoints and every stored event.</p>
        <Button variant='danger' className='mt-3' onClick={() => { setTyped(''); setDeleting(true) }}>Delete project</Button>
      </section>
      <ConfirmDialog
        open={deleting}
        title='Delete this project?'
        message={'Type the project name (' + project.name + ') to confirm. This cannot be undone.'}
        confirmText='Delete project'
        danger
        confirmDisabled={typed !== project.name}
        loading={remove.isPending}
        onConfirm={confirmDelete}
        onClose={() => setDeleting(false)}
      >
        <Input label='Project name' value={typed} onChange={(event) => setTyped(event.target.value)} className='mt-4' />
      </ConfirmDialog>
    </div>
  )
}
