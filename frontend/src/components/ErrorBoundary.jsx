import { Component } from 'react'
import { useRouteError } from 'react-router-dom'

function Fallback({ message }) {
  return (
    <div role='alert' className='mx-auto mt-24 max-w-md rounded-xl border border-danger/40 bg-surface p-6 text-center'>
      <h1 className='text-xl font-semibold'>Something went wrong</h1>
      <p className='mt-2 text-sm text-muted'>{message || 'An unexpected error occurred.'}</p>
      <button type='button' onClick={() => window.location.assign('/app')} className='mt-4 rounded-lg bg-accent px-4 py-2 text-sm font-medium text-bg'>
        Reload the app
      </button>
    </div>
  )
}

// App-level: catches render errors anywhere below it.
export default class ErrorBoundary extends Component {
  state = { error: null }

  static getDerivedStateFromError(error) {
    return { error }
  }

  render() {
    if (this.state.error) return <Fallback message={this.state.error.message} />
    return this.props.children
  }
}

// Route-level: used as the router's errorElement.
export function RouteError() {
  const error = useRouteError()
  return <Fallback message={error && error.message} />
}
