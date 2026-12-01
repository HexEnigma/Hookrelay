import { createBrowserRouter } from 'react-router-dom'
import { RouteError } from './components/ErrorBoundary'
import ProtectedRoute from './components/ProtectedRoute'
import AppLayout from './layouts/AppLayout'
import LandingPage from './pages/LandingPage'
import LoginPage from './pages/LoginPage'
import NotFoundPage from './pages/NotFoundPage'
import RegisterPage from './pages/RegisterPage'

// Each app page becomes its own downloadable chunk, loaded when first visited.
const lazyPage = (load) => ({ lazy: async () => ({ Component: (await load()).default }) })

export const router = createBrowserRouter([
  { path: '/', element: <LandingPage />, errorElement: <RouteError /> },
  { path: '/login', element: <LoginPage />, errorElement: <RouteError /> },
  { path: '/register', element: <RegisterPage />, errorElement: <RouteError /> },
  {
    path: '/app',
    element: <ProtectedRoute />,
    errorElement: <RouteError />,
    children: [
      {
        element: <AppLayout />,
        children: [
          { index: true, ...lazyPage(() => import('./pages/ProjectsPage')) },
          { path: 'settings', ...lazyPage(() => import('./pages/UserSettingsPage')) },
          { path: 'projects/:projectId', ...lazyPage(() => import('./pages/ProjectOverviewPage')) },
          { path: 'projects/:projectId/endpoints', ...lazyPage(() => import('./pages/EndpointsPage')) },
          { path: 'projects/:projectId/endpoints/:endpointId', ...lazyPage(() => import('./pages/EndpointSetupPage')) },
          { path: 'projects/:projectId/events', ...lazyPage(() => import('./pages/EventsPage')) },
          { path: 'projects/:projectId/events/:eventId', ...lazyPage(() => import('./pages/EventDetailPage')) },
          { path: 'projects/:projectId/settings', ...lazyPage(() => import('./pages/ProjectSettingsPage')) },
          { path: '*', element: <NotFoundPage /> },
        ],
      },
    ],
  },
  { path: '*', element: <NotFoundPage /> },
])
