import { forwardRef, useId } from 'react'

const FIELD =
  'w-full rounded-lg border bg-surface-2 px-3 py-2 text-sm text-fg placeholder:text-muted/70 transition-colors focus-visible:border-accent focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-accent/30 '

function FieldShell({ id, label, error, hint, className, children }) {
  return (
    <div className={className}>
      <label htmlFor={id} className='mb-1 block text-sm font-medium'>{label}</label>
      {children}
      {error ? (
        <p id={id + '-error'} className='mt-1 text-sm text-danger'>{error}</p>
      ) : hint ? (
        <p id={id + '-hint'} className='mt-1 text-xs text-muted'>{hint}</p>
      ) : null}
    </div>
  )
}

function describedBy(id, error, hint) {
  if (error) return id + '-error'
  return hint ? id + '-hint' : undefined
}

export const Input = forwardRef(function Input({ label, error, hint, id, className = '', ...rest }, ref) {
  const autoId = useId()
  const fieldId = id || autoId
  return (
    <FieldShell id={fieldId} label={label} error={error} hint={hint} className={className}>
      <input
        id={fieldId}
        ref={ref}
        aria-invalid={error ? 'true' : undefined}
        aria-describedby={describedBy(fieldId, error, hint)}
        className={FIELD + (error ? 'border-danger' : 'border-line')}
        {...rest}
      />
    </FieldShell>
  )
})

export const Select = forwardRef(function Select({ label, error, hint, id, className = '', children, ...rest }, ref) {
  const autoId = useId()
  const fieldId = id || autoId
  return (
    <FieldShell id={fieldId} label={label} error={error} hint={hint} className={className}>
      <select
        id={fieldId}
        ref={ref}
        aria-invalid={error ? 'true' : undefined}
        aria-describedby={describedBy(fieldId, error, hint)}
        className={FIELD + (error ? 'border-danger' : 'border-line')}
        {...rest}
      >
        {children}
      </select>
    </FieldShell>
  )
})
