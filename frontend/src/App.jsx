import { useEffect, useState } from 'react'

export default function App() {
  const [health, setHealth] = useState({ state: 'loading' })

  useEffect(() => {
    fetch('/api/v1/health/')
      .then(async (res) => {
        const data = await res.json()
        setHealth({ state: res.ok ? 'ok' : 'error', data })
      })
      .catch(() => setHealth({ state: 'error' }))
  }, [])

  return (
    <main className='min-h-screen bg-bg p-8 text-fg'>
      <h1 className='text-3xl font-semibold'>HookRelay</h1>
      <p className='mt-2 text-muted'>Skeleton check: React to Vite proxy to Django to PostgreSQL.</p>
      <div className='mt-6 max-w-sm rounded-lg border border-line bg-surface p-4 font-mono text-sm'>
        {health.state === 'loading' && <p>Checking backend...</p>}
        {health.state === 'error' && <p className='text-danger'>Backend unreachable</p>}
        {health.state === 'ok' && (
          <>
            <p>status: {health.data.status}</p>
            <p>database: {health.data.database}</p>
            <p>queue: {health.data.queue}</p>
          </>
        )}
      </div>
    </main>
  )
}
