import { AlertTriangle, CheckCircle2, Clock, Loader2, RefreshCw, ShieldCheck, ShieldOff, XCircle } from 'lucide-react'

const STYLES = {
  delivered: { label: 'Delivered', icon: CheckCircle2, class: 'text-success border-success/40' },
  retrying: { label: 'Retrying', icon: RefreshCw, class: 'text-warning border-warning/40' },
  in_progress: { label: 'Delivering', icon: Loader2, class: 'text-warning border-warning/40', spin: true },
  pending: { label: 'Queued', icon: Clock, class: 'text-neutral border-line' },
  failed: { label: 'Failed', icon: XCircle, class: 'text-danger border-danger/40' },
  rejected: { label: 'Rejected', icon: ShieldOff, class: 'text-neutral border-line' },
  verified: { label: 'Verified', icon: ShieldCheck, class: 'text-success border-success/40' },
  unverified: { label: 'Unverified', icon: AlertTriangle, class: 'text-warning border-warning/40' },
}

export default function StatusBadge({ status }) {
  const style = STYLES[status] || STYLES.pending
  const Icon = style.icon
  return (
    <span
      className={'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium ' + style.class}
    >
      <Icon className={'h-3.5 w-3.5 ' + (style.spin ? 'animate-spin' : '')} aria-hidden='true' />
      {style.label}
    </span>
  )
}
