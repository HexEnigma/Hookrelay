import { useState } from 'react'
import { Check, Copy } from 'lucide-react'
import { useToast } from '../../context/ToastContext'

export default function CopyButton({ value, label = 'Copy to clipboard' }) {
  const [copied, setCopied] = useState(false)
  const toast = useToast()

  async function copy() {
    try {
      await navigator.clipboard.writeText(value)
      setCopied(true)
      toast.success('Copied to clipboard')
      setTimeout(() => setCopied(false), 2000)
    } catch {
      toast.error('Could not copy. Select the text and copy it manually.')
    }
  }

  return (
    <button type='button' onClick={copy} aria-label={label} className='rounded p-2 text-muted hover:bg-line hover:text-fg'>
      {copied ? <Check className='h-4 w-4 text-success' aria-hidden='true' /> : <Copy className='h-4 w-4' aria-hidden='true' />}
    </button>
  )
}
