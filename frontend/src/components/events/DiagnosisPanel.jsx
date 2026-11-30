import { useState } from 'react'
import { Loader2, Sparkles } from 'lucide-react'
import Button from '../ui/Button'
import Skeleton from '../ui/Skeleton'
import { ErrorState } from '../ui/States'
import { useToast } from '../../context/ToastContext'
import { useDiagnosis, useRequestDiagnosis, useSendFeedback } from '../../hooks/queries'

const NATURE = {
  temporary: 'Likely temporary',
  configuration: 'Likely a configuration problem',
  unknown: 'Cause unclear',
}

function Card({ children }) {
  return (
    <section aria-labelledby='diagnosis-heading' className='rounded-xl border border-line bg-surface p-5'>
      <h2 id='diagnosis-heading' className='flex items-center gap-2 text-lg font-semibold'>
        <Sparkles className='h-4 w-4 text-accent' aria-hidden='true' />
        Failure diagnosis
      </h2>
      <div className='mt-3 space-y-4 text-sm'>{children}</div>
    </section>
  )
}

function Chip({ children }) {
  return <span className='rounded-full border border-line px-3 py-1 text-xs'>{children}</span>
}

export default function DiagnosisPanel({ event }) {
  const toast = useToast()
  const failed = event.status === 'failed'
  const { data: diagnosis, isLoading, error, refetch } = useDiagnosis(event.id, failed)
  const request = useRequestDiagnosis()
  const feedback = useSendFeedback()
  const [vote, setVote] = useState(null)

  async function run() {
    try {
      await request.mutateAsync(event.id)
      setVote(null)
    } catch (err) {
      toast.error(err.code === 'rate_limited' ? 'Daily diagnosis limit reached. Try again tomorrow.' : err.message)
    }
  }

  function sendVote(value) {
    setVote(value)
    feedback.mutate(
      { context: 'diagnosis:' + (diagnosis ? diagnosis.id : event.id), rating: value === 'yes' ? 5 : 1, message: '' },
      {
        onSuccess: () => toast.success('Thanks for the feedback'),
        onError: (error) => toast.error(error.message),
      },
    )
  }

  if (!failed) {
    return <Card><p className='text-muted'>A diagnosis is available when an event has failed.</p></Card>
  }
  if (isLoading) return <Card><Skeleton className='h-24' /></Card>
  if (error) {
    return <Card><ErrorState error={error} onRetry={refetch} title='Could not load the diagnosis' /></Card>
  }
  if (!diagnosis) {
    return (
      <Card>
        <p className='text-muted'>
          Get a plain-English explanation of why this event failed. Only redacted failure details are analysed, never your full payload.
        </p>
        <Button onClick={run} loading={request.isPending}>Diagnose failure</Button>
      </Card>
    )
  }
  if (diagnosis.status === 'pending') {
    return (
      <Card>
        <p role='status' className='flex items-center gap-2 text-muted'>
          <Loader2 className='h-4 w-4 animate-spin' aria-hidden='true' />
          Analysing the failure...
        </p>
      </Card>
    )
  }
  if (diagnosis.status === 'error' || !diagnosis.result) {
    return (
      <Card>
        <p role='alert' className='text-danger'>Diagnosis unavailable right now.</p>
        <Button variant='secondary' onClick={run} loading={request.isPending}>Try again</Button>
      </Card>
    )
  }

  const result = diagnosis.result
  return (
    <Card>
      <p className='text-xs text-muted'>
        {diagnosis.source === 'llm'
          ? 'AI-generated explanation. Treat it as a hypothesis, not a fact.'
          : 'Rule-based analysis (the AI service was not used).'}
      </p>
      {diagnosis.stale && (
        <div role='note' className='rounded-lg border border-warning/40 bg-warning/5 p-3 text-warning'>
          New attempts have happened since this diagnosis was made.
          <div className='mt-2'>
            <Button variant='secondary' onClick={run} loading={request.isPending}>Re-diagnose</Button>
          </div>
        </div>
      )}
      <div>
        <h3 className='font-medium'>What happened</h3>
        <p className='mt-1 text-muted'>{result.summary}</p>
      </div>
      <div>
        <h3 className='font-medium'>Likely cause</h3>
        <p className='mt-1 text-muted'>{result.likely_cause}</p>
      </div>
      <div>
        <h3 className='font-medium'>Evidence</h3>
        <ul className='mt-1 list-disc space-y-1 pl-5 text-muted'>
          {result.evidence.map((item, index) => <li key={index}>{item.detail}</li>)}
        </ul>
      </div>
      <div>
        <h3 className='font-medium'>Recommended steps</h3>
        <ol className='mt-1 list-decimal space-y-1 pl-5 text-muted'>
          {result.recommended_steps.map((step, index) => <li key={index}>{step}</li>)}
        </ol>
      </div>
      <div className='flex flex-wrap gap-2'>
        <Chip>{NATURE[result.failure_nature] || NATURE.unknown}</Chip>
        <Chip>Confidence: {result.confidence}</Chip>
      </div>
      {result.caveats && <p className='text-xs text-muted'>{result.caveats}</p>}
      <div className='flex items-center gap-2 border-t border-line pt-3'>
        <span className='text-muted'>Was this useful?</span>
        {[['yes', 'Yes'], ['no', 'No']].map(([value, label]) => (
          <button
            key={value}
            type='button'
            aria-pressed={vote === value}
            onClick={() => sendVote(value)}
            className={'rounded-lg border px-3 py-1 ' + (vote === value ? 'border-accent text-accent' : 'border-line text-muted hover:text-fg')}
          >
            {label}
          </button>
        ))}
      </div>
    </Card>
  )
}
