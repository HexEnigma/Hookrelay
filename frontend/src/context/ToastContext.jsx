import { createContext, useCallback, useContext, useMemo, useState } from 'react'
import { CheckCircle2, Info, X, XCircle } from 'lucide-react'

const ToastContext = createContext(null)
let nextId = 1

const VARIANT_STYLES = {
  success: { border: 'border-success/50', icon: CheckCircle2, iconClass: 'text-success' },
  error: { border: 'border-danger/60', icon: XCircle, iconClass: 'text-danger' },
  info: { border: 'border-line', icon: Info, iconClass: 'text-accent' },
}

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([])

  const dismiss = useCallback((id) => {
    setToasts((current) => current.filter((toast) => toast.id !== id))
  }, [])

  const push = useCallback(
    (variant, message) => {
      const id = nextId++
      setToasts((current) => [...current, { id, variant, message }])
      if (variant !== 'error') setTimeout(() => dismiss(id), 5000) // errors stay until dismissed
    },
    [dismiss],
  )

  const api = useMemo(
    () => ({
      success: (message) => push('success', message),
      error: (message) => push('error', message),
      info: (message) => push('info', message),
    }),
    [push],
  )

  return (
    <ToastContext.Provider value={api}>
      {children}
      <div aria-live='polite' className='fixed bottom-4 right-4 z-50 flex w-80 max-w-[calc(100vw-2rem)] flex-col gap-2'>
        {toasts.map((toast) => {
          const style = VARIANT_STYLES[toast.variant]
          const Icon = style.icon
          return (
            <div
              key={toast.id}
              role={toast.variant === 'error' ? 'alert' : 'status'}
              className={'flex items-start gap-3 rounded-lg border bg-surface p-3 text-sm shadow-lg shadow-black/30 ' + style.border}
            >
              <Icon className={'mt-0.5 h-4 w-4 shrink-0 ' + style.iconClass} aria-hidden='true' />
              <span className='min-w-0 flex-1 break-words'>{toast.message}</span>
              <button type='button' aria-label='Dismiss notification' onClick={() => dismiss(toast.id)} className='text-muted hover:text-fg'>
                <X className='h-4 w-4' aria-hidden='true' />
              </button>
            </div>
          )
        })}
      </div>
    </ToastContext.Provider>
  )
}

export function useToast() {
  const context = useContext(ToastContext)
  if (!context) throw new Error('useToast must be used inside ToastProvider')
  return context
}
