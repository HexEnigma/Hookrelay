import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, Navigate } from 'react-router-dom'
import AuthCard from '../components/AuthCard'
import Button from '../components/ui/Button'
import { Input } from '../components/ui/Input'
import { useAuth } from '../context/AuthContext'
import { applyServerErrors } from '../lib/forms'

export default function RegisterPage() {
  const { status, register: registerAccount } = useAuth()
  const [formError, setFormError] = useState(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm({ defaultValues: { display_name: '', email: '', password: '' } })

  if (status === 'loading') return <p role='status' className='p-8 text-muted'>Checking your session...</p>
  if (status === 'authenticated') return <Navigate to='/app' replace />

  async function onSubmit(values) {
    setFormError(null)
    try {
      await registerAccount(values)
    } catch (error) {
      if (error.code === 'conflict') {
        setError('email', { type: 'server', message: error.message })
      } else if (!applyServerErrors(error, setError, ['email', 'password', 'display_name'])) {
        setFormError(error.message)
      }
    }
  }

  return (
    <AuthCard title='Create your account' footer={<>Already registered? <Link to='/login' className='text-accent hover:underline'>Log in</Link></>}>
      <form onSubmit={handleSubmit(onSubmit)} noValidate className='space-y-4'>
        {formError && <p role='alert' className='rounded-lg border border-danger/40 bg-danger/5 p-3 text-sm text-danger'>{formError}</p>}
        <Input label='Name' autoComplete='name' error={errors.display_name && errors.display_name.message}
          {...register('display_name', { required: 'Name is required.' })} />
        <Input label='Email' type='email' autoComplete='email' error={errors.email && errors.email.message}
          {...register('email', { required: 'Email is required.' })} />
        <Input label='Password' type='password' autoComplete='new-password' hint='At least 10 characters.'
          error={errors.password && errors.password.message}
          {...register('password', { required: 'Password is required.', minLength: { value: 10, message: 'Use at least 10 characters.' } })} />
        <Button type='submit' loading={isSubmitting} className='w-full'>Create account</Button>
      </form>
    </AuthCard>
  )
}
