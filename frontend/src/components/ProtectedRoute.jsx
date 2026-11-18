import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

export default function ProtectedRoute() {
  const { status } = useAuth()
  const location = useLocation()
  if (status === 'loading') {
    return <p role='status' className='p-8 text-muted'>Checking your session...</p>
  }
  if (status === 'anonymous') {
    return <Navigate to='/login' replace state={{ from: location }} />
  }
  return <Outlet />
}
