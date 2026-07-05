import { createContext, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import type { User } from '@supabase/supabase-js'

import { getSupabase } from '../lib/supabaseClient'

type AuthContextValue = {
  user: User | null
  loading: boolean
  isConfigured: boolean
  isGuest: boolean
  signIn: (email: string, password: string) => Promise<void>
  signUp: (email: string, password: string) => Promise<{ needsConfirmation: boolean }>
  signOut: () => Promise<void>
  continueAsGuest: () => void
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined)
const GUEST_KEY = 'ria_guest'

export function AuthProvider({ children }: { children: ReactNode }) {
  const supabase = getSupabase()
  const isConfigured = Boolean(supabase)
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState<boolean>(isConfigured)
  const [isGuest, setIsGuest] = useState<boolean>(() => localStorage.getItem(GUEST_KEY) === '1')

  useEffect(() => {
    if (!supabase) {
      setLoading(false)
      return
    }
    let mounted = true
    supabase.auth.getSession().then(({ data }) => {
      if (!mounted) return
      setUser(data.session?.user ?? null)
      setLoading(false)
    })
    const { data: sub } = supabase.auth.onAuthStateChange((_event, session) => {
      setUser(session?.user ?? null)
    })
    return () => {
      mounted = false
      sub.subscription.unsubscribe()
    }
  }, [supabase])

  async function signIn(email: string, password: string) {
    if (!supabase) throw new Error('Auth is not configured.')
    const { error } = await supabase.auth.signInWithPassword({ email, password })
    if (error) throw new Error(error.message)
    localStorage.removeItem(GUEST_KEY)
    setIsGuest(false)
  }

  async function signUp(email: string, password: string) {
    if (!supabase) throw new Error('Auth is not configured.')
    const { data, error } = await supabase.auth.signUp({ email, password })
    if (error) throw new Error(error.message)
    // If email confirmation is enabled, there is no active session yet.
    const needsConfirmation = !data.session
    if (!needsConfirmation) {
      localStorage.removeItem(GUEST_KEY)
      setIsGuest(false)
    }
    return { needsConfirmation }
  }

  async function signOut() {
    if (supabase) await supabase.auth.signOut()
    localStorage.removeItem(GUEST_KEY)
    setIsGuest(false)
    setUser(null)
  }

  function continueAsGuest() {
    localStorage.setItem(GUEST_KEY, '1')
    setIsGuest(true)
  }

  const value = useMemo<AuthContextValue>(
    () => ({ user, loading, isConfigured, isGuest, signIn, signUp, signOut, continueAsGuest }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [user, loading, isConfigured, isGuest],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within an AuthProvider')
  return ctx
}
