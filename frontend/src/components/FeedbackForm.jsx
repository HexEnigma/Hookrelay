import { useForm } from 'react-hook-form'
import Button from './ui/Button'
import { Select } from './ui/Input'
import { useToast } from '../context/ToastContext'
import { useSendFeedback } from '../hooks/queries'
import { applyServerErrors } from '../lib/forms'

export default function FeedbackForm() {
  const toast = useToast()
  const send = useSendFeedback()
  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors },
  } = useForm({ defaultValues: { rating: '', message: '' } })

  async function onSubmit(values) {
    try {
      await send.mutateAsync({
        context: 'account/feedback',
        rating: values.rating ? Number(values.rating) : null,
        message: values.message,
      })
      toast.success('Thank you for your feedback')
      reset()
    } catch (error) {
      if (!applyServerErrors(error, setError, ['message', 'rating'])) toast.error(error.message)
    }
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className='max-w-lg space-y-4'>
      <Select label='How is HookRelay working for you? (optional)' error={errors.rating && errors.rating.message} {...register('rating')}>
        <option value=''>No rating</option>
        {[5, 4, 3, 2, 1].map((value) => <option key={value} value={value}>{value} of 5</option>)}
      </Select>
      <div>
        <label htmlFor='feedback-message' className='mb-1 block text-sm font-medium'>What was confusing, or what broke?</label>
        <textarea
          id='feedback-message'
          rows={4}
          maxLength={2000}
          {...register('message')}
          aria-invalid={errors.message ? 'true' : undefined}
          className='w-full rounded-lg border border-line bg-surface-2 px-3 py-2 text-sm text-fg placeholder:text-muted/70 transition-colors focus-visible:border-accent focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-accent/30'
        />
        {errors.message && <p className='mt-1 text-sm text-danger'>{errors.message.message}</p>}
      </div>
      <Button type='submit' loading={send.isPending}>Send feedback</Button>
    </form>
  )
}
