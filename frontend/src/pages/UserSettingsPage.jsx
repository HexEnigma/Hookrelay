import { useForm } from 'react-hook-form'
import Button from '../components/ui/Button'
import FeedbackForm from '../components/FeedbackForm'
import { Input } from '../components/ui/Input'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { applyServerErrors } from '../lib/forms'

function ProfileForm() {
  const { user, updateProfile } = useAuth()
  const toast = useToast()
  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors, isDirty, isSubmitting },
  } = useForm({ defaultValues: { display_name: user.display_name } })

  async function onSubmit(values) {
    try {
      await updateProfile(values)
      toast.success('Profile saved')
      reset(values)
    } catch (error) {
      if (!applyServerErrors(error, setError, ['display_name'])) toast.error(error.message)
    }
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className='max-w-lg space-y-4 rounded-xl border border-line bg-surface p-5'>
      <Input label='Email' value={user.email} readOnly hint='Your email cannot be changed.' />
      <Input label='Name' error={errors.display_name?.message} {...register('display_name', { required: 'Name is required.' })} />
      <div className='flex justify-end'>
        <Button type='submit' loading={isSubmitting} disabled={!isDirty}>Save profile</Button>
      </div>
    </form>
  )
}

function PasswordForm() {
  const { changePassword } = useAuth()
  const toast = useToast()
  const {
    register,
    handleSubmit,
    setError,
    getValues,
    formState: { errors, isSubmitting },
  } = useForm({ defaultValues: { current_password: '', new_password: '', confirm: '' } })

  async function onSubmit(values) {
    try {
      await changePassword({ current_password: values.current_password, new_password: values.new_password })
      toast.success('Password changed. Please log in again.')
    } catch (error) {
      if (!applyServerErrors(error, setError, ['current_password', 'new_password'])) toast.error(error.message)
    }
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className='max-w-lg space-y-4 rounded-xl border border-line bg-surface p-5'>
      <Input
        label='Current password'
        type='password'
        autoComplete='current-password'
        error={errors.current_password?.message}
        {...register('current_password', { required: 'Enter your current password.' })}
      />
      <Input
        label='New password'
        type='password'
        autoComplete='new-password'
        hint='At least 10 characters.'
        error={errors.new_password?.message}
        {...register('new_password', { required: 'Enter a new password.', minLength: { value: 10, message: 'Use at least 10 characters.' } })}
      />
      <Input
        label='Confirm new password'
        type='password'
        autoComplete='new-password'
        error={errors.confirm?.message}
        {...register('confirm', { validate: (value) => value === getValues('new_password') || 'Passwords do not match.' })}
      />
      <div className='flex justify-end'>
        <Button type='submit' loading={isSubmitting}>Change password</Button>
      </div>
    </form>
  )
}

export default function UserSettingsPage() {
  return (
    <div className='space-y-10'>
      <div>
        <h1 className='text-2xl font-semibold'>Account</h1>
        <p className='mt-1 text-sm text-muted'>Your profile, password and data.</p>
      </div>
      <section aria-labelledby='profile-heading'>
        <h2 id='profile-heading' className='mb-3 text-lg font-semibold'>Profile</h2>
        <ProfileForm />
      </section>
      <section aria-labelledby='password-heading'>
        <h2 id='password-heading' className='mb-3 text-lg font-semibold'>Change password</h2>
        <p className='mb-3 max-w-lg text-sm text-muted'>Changing your password signs you out everywhere.</p>
        <PasswordForm />
      </section>
      <section aria-labelledby='feedback-heading'>
        <h2 id='feedback-heading' className='mb-3 text-lg font-semibold'>Send feedback</h2>
        <p className='mb-3 max-w-lg text-sm text-muted'>Tell us what was confusing or what broke. It goes straight to the developer.</p>
        <FeedbackForm />
      </section>
      <section aria-labelledby='data-heading' className='max-w-lg'>
        <h2 id='data-heading' className='mb-3 text-lg font-semibold'>Your data</h2>
        <div className='rounded-xl border border-line border-l-2 border-l-accent bg-surface p-4'>
          <p className='text-sm text-muted'>
            HookRelay stores the webhook payloads it receives for the retention period you set on each project (30 days by default, up to 90), then deletes them. Secrets and destination credentials are stored encrypted and are never shown again after creation. Deleting a project deletes its events immediately.
          </p>
        </div>
      </section>
    </div>
  )
}
