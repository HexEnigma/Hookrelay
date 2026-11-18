import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import * as authApi from '../api/auth'
import { setSessionExpiredHandler } from '../api/client'
import { useToast } from './ToastContext'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [state, setState] = useState({ status: 'loading', user: null })
  const toast = useToast()
  const started = useRef(false)

  // On first load, try to restore the session from the httpOnly refresh cookie.
  useEffect(() => {
    if (started.current) return
    started.current = true
    authApi
      .restoreSession()
      .then((user) => setState({ status: 'authenticated', user }))
      .catch(() => setState({ status: 'anonymous', user: null }))
  }, [])

  // If a refresh fails while the app is in use, sign the user out with an explanation.
  useEffect(() => {
    setSessionExpiredHandler(() => {
      setState({ status: 'anonymous', user: null })
      toast.info('You are signed out. Please log in again.')
    })
  }, [toast])

  const login = useCallback(async (credentials) => {
    const user = await authApi.login(credentials)
    setState({ status: 'authenticated', user })
  }, [])

  const register = useCallback(async (details) => {
    const user = await authApi.register(details)
    setState({ status: 'authenticated', user })
  }, [])

  const logout = useCallback(async () => {
    try {
      await authApi.logout()
    } finally {
      setState({ status: 'anonymous', user: null })
    }
  }, [])

  const updateProfile = useCallback(async (body) => {
    const user = await authApi.updateMe(body)
    setState((current) => ({ ...current, user }))
  }, [])

  const changePassword = useCallback(async (body) => {
    await authApi.changePassword(body)
    setState({ status: 'anonymous', user: null })
  }, [])

  const value = useMemo(
    () => ({ ...state, login, register, logout, updateProfile, changePassword }),
    [state, login, register, logout, updateProfile, changePassword],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  return context
}
