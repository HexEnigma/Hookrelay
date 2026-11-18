import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, Navigate, useLocation } from 'react-router-dom'
import AuthCard from '../components/AuthCard'
import Button from '../components/ui/Button'
import { Input } from '../components/ui/Input'
import { useAuth } from '../context/AuthContext'
import { applyServerErrors } from '../lib/forms'

export default function LoginPage() {
  const { status, login } = useAuth()
  const location = useLocation()
  const [formError, setFormError] = useState(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm({ defaultValues: { email: '', password: '' } })

  if (status === 'loading') return <p role='status' className='p-8 text-muted'>Checking your session...</p>
  if (status === 'authenticated') {
    const target = (location.state && location.state.from && location.state.from.pathname) || '/app'
    return <Navigate to={target} replace />
  }

  async function onSubmit(values) {
    setFormError(null)
    try {
      await login(values)
    } catch (error) {
      if (!applyServerErrors(error, setError, ['email', 'password'])) setFormError(error.message)
    }
  }

  return (
    <AuthCard title='Log in' footer={<>No account yet? <Link to='/register' className='text-accent hover:underline'>Create one</Link></>}>
      <form onSubmit={handleSubmit(onSubmit)} noValidate className='space-y-4'>
        {formError && <p role='alert' className='rounded-lg border border-danger/40 bg-danger/5 p-3 text-sm text-danger'>{formError}</p>}
        <Input label='Email' type='email' autoComplete='email' error={errors.email && errors.email.message}
          {...register('email', { required: 'Email is required.' })} />
        <Input label='Password' type='password' autoComplete='current-password' error={errors.password && errors.password.message}
          {...register('password', { required: 'Password is required.' })} />
        <Button type='submit' loading={isSubmitting} className='w-full'>Log in</Button>
      </form>
    </AuthCard>
  )
}
