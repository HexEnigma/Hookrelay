import { useState } from 'react'
import { NavLink, Outlet, useMatch, useNavigate } from 'react-router-dom'
import { Activity, Folder, LayoutDashboard, LogOut, Menu, Plug, Settings } from 'lucide-react'
import { USE_MOCK_EVENTS } from '../api/events'
import Skeleton from '../components/ui/Skeleton'
import { useAuth } from '../context/AuthContext'
import { useProject } from '../hooks/queries'

function NavItem({ to, end, icon: Icon, onNavigate, children }) {
  return (
    <NavLink
      to={to}
      end={end}
      onClick={onNavigate}
      className={({ isActive }) =>
        'group relative flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors ' +
        (isActive
          ? 'bg-surface-2 text-accent before:absolute before:left-0 before:top-1/2 before:h-5 before:-translate-y-1/2 before:rounded-r before:border-l-2 before:border-accent'
          : 'text-muted hover:bg-surface-2 hover:text-fg')
      }
    >
      <Icon className='h-4 w-4' aria-hidden='true' />
      {children}
    </NavLink>
  )
}

export default function AppLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const match = useMatch('/app/projects/:projectId/*')
  const projectId = match ? match.params.projectId : undefined
  const { data: project } = useProject(projectId)
  const close = () => setOpen(false)

  async function handleLogout() {
    await logout()
    navigate('/login')
  }

  return (
    <div className='min-h-screen md:flex'>
      <a href='#main' className='sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-accent focus:px-3 focus:py-2 focus:text-bg'>
        Skip to content
      </a>
      <header className='sticky top-0 z-30 flex items-center justify-between border-b border-line bg-surface/95 px-4 py-3 backdrop-blur md:hidden'>
        <span className='font-mono font-semibold text-accent'>HookRelay</span>
        <button type='button' aria-label='Toggle navigation' aria-expanded={open} onClick={() => setOpen(!open)} className='rounded p-1 hover:bg-surface-2'>
          <Menu className='h-6 w-6' aria-hidden='true' />
        </button>
      </header>

      {open && (
        <div className='fixed inset-0 z-30 bg-black/50 md:hidden' onClick={close} aria-hidden='true' />
      )}

      <aside
        className={
          (open ? 'fixed inset-y-0 left-0 z-40 block w-72 overflow-y-auto shadow-2xl shadow-black/50' : 'hidden') +
          ' shrink-0 border-line bg-surface p-4 md:sticky md:top-0 md:block md:h-screen md:w-60 md:overflow-y-auto md:border-r md:shadow-none'
        }
      >
        <p className='mb-6 hidden font-mono text-lg font-semibold text-accent md:block'>HookRelay</p>
        <nav aria-label='Main' className='space-y-0.5'>
          {projectId ? (
            <>
              <NavItem to='/app' end icon={Folder} onNavigate={close}>All projects</NavItem>
              <div className='px-3 pb-1 pt-4 text-xs uppercase tracking-wide text-muted'>
                {project ? <span className='truncate text-fg/70 normal-case'>{project.name}</span> : <Skeleton className='h-4 w-24' />}
              </div>
              <NavItem to={'/app/projects/' + projectId} end icon={LayoutDashboard} onNavigate={close}>Overview</NavItem>
              <NavItem to={'/app/projects/' + projectId + '/endpoints'} icon={Plug} onNavigate={close}>Endpoints</NavItem>
              <NavItem to={'/app/projects/' + projectId + '/events'} icon={Activity} onNavigate={close}>Events</NavItem>
              <NavItem to={'/app/projects/' + projectId + '/settings'} icon={Settings} onNavigate={close}>Project settings</NavItem>
            </>
          ) : (
            <NavItem to='/app' end icon={Folder} onNavigate={close}>Projects</NavItem>
          )}
        </nav>
        <div className='mt-6 border-t border-line pt-4'>
          <p className='truncate px-3 text-xs text-muted'>{user && user.email}</p>
          <div className='mt-2 space-y-0.5'>
            <NavItem to='/app/settings' icon={Settings} onNavigate={close}>Account</NavItem>
            <button
              type='button'
              onClick={handleLogout}
              className='flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-muted transition-colors hover:bg-surface-2 hover:text-fg'
            >
              <LogOut className='h-4 w-4' aria-hidden='true' />
              Log out
            </button>
          </div>
        </div>
      </aside>

      <main id='main' className='min-w-0 flex-1 p-4 md:p-8'>
        <div className='mx-auto max-w-[1200px]'>
          {projectId && USE_MOCK_EVENTS && (
            <p role='note' className='mb-4 rounded-lg border border-warning/40 bg-warning/5 px-3 py-2 text-sm text-warning'>
              Demo data: events, metrics and diagnoses on these pages are simulated until the delivery engine is connected.
            </p>
          )}
          <Outlet />
        </div>
      </main>
    </div>
  )
}
