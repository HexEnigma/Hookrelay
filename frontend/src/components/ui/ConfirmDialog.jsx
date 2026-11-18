import { AlertTriangle } from 'lucide-react'
import Button from './Button'
import Dialog from './Dialog'

export default function ConfirmDialog({
  open,
  title,
  message,
  confirmText = 'Confirm',
  danger = false,
  loading = false,
  confirmDisabled = false,
  onConfirm,
  onClose,
  children,
}) {
  return (
    <Dialog open={open} onClose={onClose} title={title}>
      <div className={danger ? 'flex gap-3' : ''}>
        {danger && (
          <span className='mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-danger/10 text-danger'>
            <AlertTriangle className='h-5 w-5' aria-hidden='true' />
          </span>
        )}
        <p className='text-sm text-muted'>{message}</p>
      </div>
      {children}
      <div className='mt-6 flex justify-end gap-2'>
        <Button variant='secondary' onClick={onClose}>Cancel</Button>
        <Button variant={danger ? 'danger' : 'primary'} loading={loading} disabled={confirmDisabled} onClick={onConfirm}>
          {confirmText}
        </Button>
      </div>
    </Dialog>
  )
}
