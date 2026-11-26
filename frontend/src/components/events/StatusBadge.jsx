import { AlertTriangle, CheckCircle2, Clock, Loader2, RefreshCw, ShieldCheck, ShieldOff, XCircle } from 'lucide-react'

const STATUS = {
  delivered: { label: 'Delivered', tone: 'text-success border-success/40', icon: CheckCircle2 },
  retrying: { label: 'Retrying', tone: 'text-warning border-warning/40', icon: RefreshCw },
  in_progress: { label: 'Delivering', tone: 'text-warning border-warning/40', icon: Loader2 },
  pending: { label: 'Queued', tone: 'text-neutral border-neutral/40', icon: Clock },
  failed: { label: 'Failed', tone: 'text-danger border-danger/40', icon: XCircle },
  rejected: { label: 'Rejected', tone: 'text-neutral border-neutral/40', icon: ShieldOff },
}

const BASE = 'inline-flex items-center gap-1 whitespace-nowrap rounded-full border px-2 py-0.5 text-xs font-medium '

export function StatusBadge({ status }) {
  const entry = STATUS[status] || { label: status, tone: 'text-neutral border-neutral/40', icon: Clock }
  const Icon = entry.icon
  return (
    <span className={BASE + entry.tone}>
      <Icon className='h-3 w-3' aria-hidden='true' />
      {entry.label}
    </span>
  )
}

export function VerificationBadge({ status }) {
  if (status === 'verified') {
    return (
      <span className={BASE + 'text-success border-success/40'}>
        <ShieldCheck className='h-3 w-3' aria-hidden='true' />Verified
      </span>
    )
  }
  if (status === 'failed') {
    return (
      <span className={BASE + 'text-danger border-danger/40'}>
        <ShieldOff className='h-3 w-3' aria-hidden='true' />Invalid signature
      </span>
    )
  }
  return (
    <span className={BASE + 'text-warning border-warning/40'}>
      <AlertTriangle className='h-3 w-3' aria-hidden='true' />Unverified
    </span>
  )
}
