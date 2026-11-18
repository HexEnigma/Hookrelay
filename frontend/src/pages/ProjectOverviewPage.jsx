import { Link, useParams } from 'react-router-dom'
import { LayoutDashboard } from 'lucide-react'
import Skeleton from '../components/ui/Skeleton'
import { EmptyState, ErrorState } from '../components/ui/States'
import { useProject } from '../hooks/queries'

export default function ProjectOverviewPage() {
  const { projectId } = useParams()
  const { data: project, isPending, error, refetch } = useProject(projectId)

  if (isPending) return <Skeleton className='h-24' />
  if (error) return <ErrorState error={error} onRetry={refetch} title='Could not load this project' />

  return (
    <div>
      <h1 className='text-2xl font-semibold'>{project.name}</h1>
      {project.description && <p className='mt-1 text-sm text-muted'>{project.description}</p>}

      <dl className='mt-6 grid max-w-lg grid-cols-2 gap-3 sm:grid-cols-3'>
        <div className='rounded-lg border border-line bg-surface p-4'>
          <dt className='text-xs uppercase tracking-wide text-muted'>Endpoints</dt>
          <dd className='mt-1 font-mono text-2xl font-semibold'>{project.endpoint_count}</dd>
        </div>
        <div className='rounded-lg border border-line bg-surface p-4'>
          <dt className='text-xs uppercase tracking-wide text-muted'>Retention</dt>
          <dd className='mt-1 font-mono text-2xl font-semibold'>
            {project.retention_days}
            <span className='ml-1 text-sm font-normal text-muted'>days</span>
          </dd>
        </div>
      </dl>

      <div className='mt-6'>
        <EmptyState
          title='Dashboard coming soon'
          icon={LayoutDashboard}
          message='Delivery metrics, the activity chart and failed events will appear here once the delivery engine is built. For now, set up an endpoint.'
          action={
            <Link to={'/app/projects/' + projectId + '/endpoints'} className='rounded-lg bg-accent px-4 py-2 text-sm font-medium text-bg transition-colors hover:bg-[#29c4b3]'>
              Manage endpoints
            </Link>
          }
        />
      </div>
    </div>
  )
}
