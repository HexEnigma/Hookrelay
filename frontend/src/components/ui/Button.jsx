import { Loader2 } from 'lucide-react'

const VARIANTS = {
  primary:
    'bg-accent text-bg hover:bg-[#29c4b3] hover:shadow-[0_0_24px_-6px_rgba(45,212,191,0.55)] active:bg-[#24b3a3]',
  secondary: 'border border-line bg-surface-2 text-fg hover:border-[#2f3d51] hover:bg-line',
  danger: 'bg-danger text-bg hover:bg-[#f86a6a]',
  ghost: 'text-muted hover:bg-surface-2 hover:text-fg',
}

export default function Button({
  variant = 'primary',
  loading = false,
  disabled = false,
  type = 'button',
  className = '',
  children,
  ...rest
}) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={
        'inline-flex min-h-10 select-none items-center justify-center gap-2 whitespace-nowrap rounded-lg px-4 text-sm font-medium transition-all duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:cursor-not-allowed disabled:opacity-50 ' +
        VARIANTS[variant] +
        ' ' +
        className
      }
      {...rest}
    >
      {loading && <Loader2 className='h-4 w-4 animate-spin' aria-hidden='true' />}
      {children}
    </button>
  )
}
