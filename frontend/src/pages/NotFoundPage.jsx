import { Link } from 'react-router-dom'
import { Compass } from 'lucide-react'

export default function NotFoundPage() {
  return (
    <main className='mx-auto mt-24 max-w-md p-4 text-center'>
      <div className='mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-surface text-muted'>
        <Compass className='h-6 w-6' aria-hidden='true' />
      </div>
      <h1 className='text-2xl font-semibold'>Page not found</h1>
      <p className='mt-2 text-sm text-muted'>The page you are looking for does not exist.</p>
      <Link to='/app' className='mt-6 inline-block rounded-lg bg-accent px-4 py-2 text-sm font-medium text-bg transition-colors hover:bg-[#29c4b3]'>
        Go to your projects
      </Link>
    </main>
  )
}
