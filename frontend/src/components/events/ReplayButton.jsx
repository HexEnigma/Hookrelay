import { useState } from 'react'
import { RotateCw } from 'lucide-react'
import Button from '../ui/Button'
import ConfirmDialog from '../ui/ConfirmDialog'
import { useToast } from '../../context/ToastContext'
import { useReplay } from '../../hooks/queries'

export default function ReplayButton({ event, projectId }) {
  const toast = useToast()
  const replay = useReplay()
  const [open, setOpen] = useState(false)
  const delivered = event.status === 'delivered'
  const allowed = delivered || event.status === 'failed'

  async function confirm() {
    try {
      await replay.mutateAsync({ id: event.id, projectId, confirm: delivered })
      toast.success('Replay queued')
    } catch (error) {
      toast.error(error.message)
    } finally {
      setOpen(false)
    }
  }

  return (
    <>
      <Button
        variant='secondary'
        disabled={!allowed}
        onClick={() => setOpen(true)}
        title={allowed ? undefined : 'Only failed or delivered events can be replayed'}
      >
        <RotateCw className='h-4 w-4' aria-hidden='true' />
        Replay
      </Button>
      <ConfirmDialog
        open={open}
        title='Replay this event?'
        message={
          (delivered ? 'This event was already delivered. ' : '') +
          'Replaying sends it to your destination again. If your application already processed it, it may process it twice. Use the X-HookRelay-Event-Id header to de-duplicate.'
        }
        confirmText='Replay event'
        loading={replay.isPending}
        onConfirm={confirm}
        onClose={() => setOpen(false)}
      />
    </>
  )
}
