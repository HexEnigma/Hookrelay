import { Link } from 'react-router-dom'

export default function AuthCard({ title, children, footer }) {
  return (
    <main className='relative flex min-h-screen items-center justify-center overflow-hidden p-4'>
      <div
        aria-hidden='true'
        className='pointer-events-none absolute inset-0 -z-10 bg-[radial-gradient(ellipse_60%_50%_at_50%_0%,rgba(45,212,191,0.10),transparent_70%)]'
      />
      <div className='w-full max-w-sm rounded-xl border border-line bg-surface p-6 shadow-2xl shadow-black/40'>
        <Link to='/' className='font-mono text-lg font-semibold text-accent'>HookRelay</Link>
        <p className='mt-1 font-mono text-xs text-muted'>// webhook monitor</p>
        <h1 className='mb-4 mt-4 text-xl font-semibold'>{title}</h1>
        {children}
        <p className='mt-4 text-center text-sm text-muted'>{footer}</p>
      </div>
    </main>
  )
}
