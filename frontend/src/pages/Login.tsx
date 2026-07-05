import { useState } from 'react'
import type { FormEvent } from 'react'

import { Card, IconArrowRight, IconSparkles } from '../components/ui'
import { useAuth } from '../hooks/useAuth'

export default function Login() {
  const { signIn, signUp, continueAsGuest } = useAuth()
  const [mode, setMode] = useState<'signin' | 'signup'>('signin')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [info, setInfo] = useState<string | null>(null)

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setError(null)
    setInfo(null)
    setBusy(true)
    try {
      if (mode === 'signin') {
        await signIn(email, password)
      } else {
        const { needsConfirmation } = await signUp(email, password)
        if (needsConfirmation) {
          setInfo('Account created. Check your email to confirm, then sign in.')
          setMode('signin')
        }
      }
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto mt-6 max-w-md animate-fade-in">
      <div className="mb-6 text-center">
        <div className="mx-auto grid h-12 w-12 place-items-center rounded-xl bg-gradient-to-br from-signal to-[#b9791f] text-canvas shadow-sm">
          <IconSparkles className="h-6 w-6" />
        </div>
        <h1 className="mt-3 font-display text-2xl font-bold tracking-tight text-ink">
          {mode === 'signin' ? 'Welcome back' : 'Create your account'}
        </h1>
        <p className="mt-1 text-sm text-ink-muted">
          Sign in to save your resumes and reports, or continue as a guest.
        </p>
      </div>

      <Card>
        <form onSubmit={onSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-ink-muted">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              className="mt-1.5 w-full rounded-lg border border-line bg-surface2 px-3 py-2.5 text-ink placeholder:text-ink-faint focus:border-signal/50 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-ink-muted">Password</label>
            <input
              type="password"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="mt-1.5 w-full rounded-lg border border-line bg-surface2 px-3 py-2.5 text-ink placeholder:text-ink-faint focus:border-signal/50 focus:outline-none"
            />
          </div>

          {error && <div className="rounded-lg border border-gap/40 bg-gap-soft px-3 py-2 text-sm text-gap">{error}</div>}
          {info && <div className="rounded-lg border border-matched/40 bg-matched-soft px-3 py-2 text-sm text-matched">{info}</div>}

          <button
            type="submit"
            disabled={busy}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-signal px-4 py-2.5 font-semibold text-canvas shadow-sm transition hover:bg-signal-hi disabled:opacity-50"
          >
            {busy && <span className="h-4 w-4 animate-spin rounded-full border-2 border-canvas/40 border-t-canvas" />}
            {mode === 'signin' ? 'Sign in' : 'Sign up'}
            {!busy && <IconArrowRight className="h-4 w-4" />}
          </button>
        </form>

        <div className="mt-4 text-center text-sm text-ink-muted">
          {mode === 'signin' ? "Don't have an account? " : 'Already have an account? '}
          <button
            onClick={() => {
              setMode(mode === 'signin' ? 'signup' : 'signin')
              setError(null)
              setInfo(null)
            }}
            className="font-semibold text-signal hover:text-signal-hi"
          >
            {mode === 'signin' ? 'Sign up' : 'Sign in'}
          </button>
        </div>
      </Card>

      <div className="mt-4 text-center">
        <button onClick={continueAsGuest} className="text-sm font-medium text-ink-muted underline-offset-2 hover:text-ink hover:underline">
          Continue as guest →
        </button>
      </div>
    </div>
  )
}
