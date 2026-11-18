import { createBrowserRouter } from 'react-router-dom'
import { RouteError } from './components/ErrorBoundary'
import ProtectedRoute from './components/ProtectedRoute'
import AppLayout from './layouts/AppLayout'
import EndpointSetupPage from './pages/EndpointSetupPage'
import EndpointsPage from './pages/EndpointsPage'
import LandingPage from './pages/LandingPage'
import LoginPage from './pages/LoginPage'
import NotFoundPage from './pages/NotFoundPage'
import PlaceholderPage from './pages/PlaceholderPage'
import ProjectOverviewPage from './pages/ProjectOverviewPage'
import ProjectSettingsPage from './pages/ProjectSettingsPage'
import ProjectsPage from './pages/ProjectsPage'
import RegisterPage from './pages/RegisterPage'
import UserSettingsPage from './pages/UserSettingsPage'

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
          { index: true, element: <ProjectsPage /> },
          { path: 'settings', element: <UserSettingsPage /> },
          { path: 'projects/:projectId', element: <ProjectOverviewPage /> },
          { path: 'projects/:projectId/endpoints', element: <EndpointsPage /> },
          { path: 'projects/:projectId/endpoints/:endpointId', element: <EndpointSetupPage /> },
          {
            path: 'projects/:projectId/events',
            element: (
              <PlaceholderPage title='Events'>
                The event feed, event details, attempt history and replay arrive in Phase 6 and 7, after the delivery engine exists.
              </PlaceholderPage>
            ),
          },
          { path: 'projects/:projectId/settings', element: <ProjectSettingsPage /> },
          { path: '*', element: <NotFoundPage /> },
        ],
      },
    ],
  },
  { path: '*', element: <NotFoundPage /> },
])
