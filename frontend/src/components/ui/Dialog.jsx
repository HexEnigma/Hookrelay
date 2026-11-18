import { useEffect, useId, useRef } from 'react'
import { X } from 'lucide-react'

export default function Dialog({ open, onClose, title, children, className = '' }) {
  const ref = useRef(null)
  const titleId = useId()

  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    if (open && !dialog.open) dialog.showModal()
    if (!open && dialog.open) dialog.close()
  }, [open])

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onClose={onClose}
      onClick={(event) => {
        if (event.target === ref.current) onClose() // click on the backdrop
      }}
      className={
        'm-auto w-full max-w-lg rounded-xl border border-line bg-surface p-0 text-fg shadow-2xl shadow-black/40 backdrop:bg-black/60 backdrop:backdrop-blur-sm ' +
        className
      }
    >
      {open && (
        <div className='p-6'>
          <div className='mb-4 flex items-start justify-between gap-4'>
            <h2 id={titleId} className='text-lg font-semibold'>{title}</h2>
            <button type='button' onClick={onClose} aria-label='Close dialog' className='rounded p-1 text-muted hover:bg-surface-2 hover:text-fg'>
              <X className='h-5 w-5' aria-hidden='true' />
            </button>
          </div>
          {children}
        </div>
      )}
    </dialog>
  )
}
