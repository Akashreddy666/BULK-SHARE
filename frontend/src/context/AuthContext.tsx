import React, { createContext, useContext, useEffect, useState } from 'react'
import { User, UserRole } from '@/types'
import { api, getStoredToken, setStoredToken } from '@/services/api'
import { supabase } from '@/services/supabase'
import { demoModeEnabled } from '@/lib/demoMode'

interface AuthContextType {
  user: User | null
  token: string | null
  isLoading: boolean
  error: string | null
  demoMode: boolean
  loginWithPassword: (email: string, password: string) => Promise<void>
  registerWithPassword: (email: string, password: string, fullName: string, role: UserRole) => Promise<'authenticated' | 'confirm-email'>
  loginWithGoogle: () => Promise<void>
  demoLogin: (role: UserRole, email?: string) => Promise<void>
  logout: () => void
  refreshProfile: () => Promise<void>
  updateProfile: (data: Partial<Pick<User, 'full_name' | 'phone' | 'neighborhood_id'>>) => Promise<void>
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

function requireSupabase() {
  if (!supabase) throw new Error('Email accounts require Supabase Auth. Choose a demo persona to explore locally.')
  return supabase
}

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null)
  const [token, setToken] = useState<string | null>(getStoredToken())
  const [isLoading, setIsLoading] = useState<boolean>(true)
  const [error, setError] = useState<string | null>(null)
  const demoMode = demoModeEnabled

  const refreshProfile = async () => {
    try {
      const profile = await api.getMe()
      setUser(profile)
    } catch {
      // Token expired or invalid
      setStoredToken(null)
      setToken(null)
      setUser(null)
    }
  }

  const establishSession = async (accessToken: string) => {
    const profile = await api.getMe(accessToken)
    setStoredToken(accessToken)
    setToken(accessToken)
    setUser(profile)
  }

  useEffect(() => {
    const initAuth = async () => {
      try {
        const stored = getStoredToken()
        const accessToken = stored || (await supabase?.auth.getSession())?.data.session?.access_token
        if (accessToken) await establishSession(accessToken)
      } catch {
        setStoredToken(null)
        setToken(null)
        setUser(null)
      } finally {
        setIsLoading(false)
      }
    }

    void initAuth()
  }, [])

  useEffect(() => {
    // Supabase refreshes access tokens automatically; keep API requests in sync.
    // Demo tokens are isolated in sessionStorage and must not be overwritten.
    const listener = supabase?.auth.onAuthStateChange?.((event, session) => {
      if (event === 'TOKEN_REFRESHED' && session && !sessionStorage.getItem('bulkshare_demo_session')) {
        setStoredToken(session.access_token, false)
        setToken(session.access_token)
      }
    })
    return () => { listener?.data.subscription.unsubscribe() }
  }, [])

  const loginWithPassword = async (email: string, password: string) => {
    setIsLoading(true)
    setError(null)
    try {
      const { data, error: authError } = await requireSupabase().auth.signInWithPassword({ email, password })
      if (authError) throw authError
      if (!data.session) throw new Error('Sign-in did not return a session. Try again.')
      await establishSession(data.session.access_token)
    } finally {
      setIsLoading(false)
    }
  }

  const registerWithPassword = async (
    email: string,
    password: string,
    fullName: string,
    role: UserRole,
  ): Promise<'authenticated' | 'confirm-email'> => {
    setIsLoading(true)
    setError(null)
    try {
      const { data, error: authError } = await requireSupabase().auth.signUp({
        email,
        password,
        options: { data: { full_name: fullName, role } },
      })
      if (authError) throw authError
      if (!data.session) return 'confirm-email'
      await establishSession(data.session.access_token)
      return 'authenticated'
    } finally {
      setIsLoading(false)
    }
  }

  const loginWithGoogle = async () => {
    const { error: authError } = await requireSupabase().auth.signInWithOAuth({
      provider: 'google',
      options: { redirectTo: window.location.origin },
    })
    if (authError) throw authError
  }

  const demoLogin = async (role: UserRole, email?: string) => {
    if (!demoModeEnabled) throw new Error('Demo sign-in is not enabled on this website.')
    setIsLoading(true)
    setError(null)
    try {
      const res = await api.demoLogin(role, email)
      setStoredToken(res.access_token, true)
      setToken(res.access_token)
      setUser(res.user)
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Demo login failed'
      setError(msg)
      throw err
    } finally {
      setIsLoading(false)
    }
  }

  const logout = () => {
    supabase?.auth.signOut().catch(() => {})
    setStoredToken(null)
    setToken(null)
    setUser(null)
  }

  const updateProfile = async (data: Partial<Pick<User, 'full_name' | 'phone' | 'neighborhood_id'>>) => {
    const updated = await api.updateMe(data)
    setUser(updated)
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isLoading,
        error,
        demoMode,
        loginWithPassword,
        registerWithPassword,
        loginWithGoogle,
        demoLogin,
        logout,
        refreshProfile,
        updateProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}
