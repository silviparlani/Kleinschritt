import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Sprout } from 'lucide-react'
import { api, setCsrfToken } from './api'

type User = { uid: string; email: string }
type Session = { mode: string; authenticated: boolean; user: User | null; csrfToken?: string; firebase?: Record<string, string>; authEmulatorUrl?: string }
type Actions = { signOut?: () => Promise<void> }

export function AuthGate({ children }: { children: (actions: Actions) => ReactNode }) {
  const [session, setSession] = useState<Session | null>(null)
  const [expired, setExpired] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [message, setMessage] = useState('')
  const [creating, setCreating] = useState(false)
  const lock = useRef(false)

  async function bootstrap() {
    try {
      const next = await api<Session>('/auth/session')
      setCsrfToken(next.csrfToken)
      setSession(next); setError('')
    } catch (e) { setError((e as Error).message) }
  }
  useEffect(() => {
    void bootstrap()
    const ended = () => setExpired(true)
    window.addEventListener('session-ended', ended)
    return () => window.removeEventListener('session-ended', ended)
  }, [])

  async function authenticate(action: 'login' | 'register' | 'reset') {
    if (lock.current || !session?.firebase) return
    lock.current = true; setBusy(true); setError(''); setMessage('')
    try {
      const sdk = await import('firebase/auth')
      const { initializeApp, getApps } = await import('firebase/app')
      const app = getApps()[0] || initializeApp(session.firebase)
      const auth = sdk.getAuth(app)
      if (session.authEmulatorUrl && !auth.emulatorConfig) sdk.connectAuthEmulator(auth, session.authEmulatorUrl)
      await sdk.setPersistence(auth, sdk.inMemoryPersistence)
      try {
        if (action === 'reset') {
          await sdk.sendPasswordResetEmail(auth, email.trim())
          setMessage('If this account exists, a reset link has been sent.'); return
        }
        const credential = action === 'register'
          ? await sdk.createUserWithEmailAndPassword(auth, email.trim(), password)
          : await sdk.signInWithEmailAndPassword(auth, email.trim(), password)
        if (!credential.user.emailVerified) {
          await sdk.sendEmailVerification(credential.user)
          setMessage('Check your email to verify your account, then sign in.'); setCreating(false); return
        }
        // Refresh the CSRF token without discarding any open lesson state.
        const fresh = await api<Session>('/auth/session')
        setCsrfToken(fresh.csrfToken)
        const result = await api<{ authenticated: boolean; user: User }>('/auth/session-login', { idToken: await credential.user.getIdToken() })
        setSession({ ...fresh, ...result }); setExpired(false); setPassword('')
      } finally { await sdk.signOut(auth) }
    } catch (e) {
      const code = (e as { code?: string }).code || ''
      const messages: Record<string, string> = {
        'auth/invalid-credential': 'Check your email and password.', 'auth/wrong-password': 'Check your email and password.',
        'auth/user-not-found': 'Check your email and password.', 'auth/invalid-email': 'Enter a valid email address.',
        'auth/email-already-in-use': 'This account exists. Sign in or reset your password.',
        'auth/weak-password': 'Use a password of at least six characters.',
        'auth/too-many-requests': 'Please wait a little before trying again.',
        'auth/network-request-failed': 'Check your connection and try again.',
      }
      setError(messages[code] || (code.startsWith('auth/') ? 'Sign-in is unavailable. Please try again.' : (e as Error).message))
    } finally { lock.current = false; setBusy(false) }
  }

  async function signOut() {
    await api('/auth/logout', {})
    setSession(current => current ? { ...current, authenticated: false, user: null } : current)
    setExpired(false); setPassword(''); setMessage('')
    window.history.replaceState({}, '', '/')
  }
  const signedIn = session?.authenticated
  const showLogin = session && (!signedIn || expired)
  return <>
    {signedIn && <div key={session.user?.uid || 'local'} hidden={expired}>{children({ signOut: session.mode === 'local-preview' ? undefined : signOut })}</div>}
    {(!session || showLogin) && <>
      <header className="app-header"><div className="brand"><Sprout size={28}/><span>Kleinschritt</span></div></header>
      <main className="auth-page">
        {!session ? <>{error ? <div role="alert" className="error"><p>{error}</p><button onClick={() => void bootstrap()}>Retry</button></div> : <p role="status">Loading…</p>}</> : <>
          <h1>{creating ? 'Create account' : 'Sign in'}</h1>
          {expired && <p>Your session ended. Sign in to continue your lesson.</p>}
          <form onSubmit={event => { event.preventDefault(); void authenticate(creating ? 'register' : 'login') }}>
            <label htmlFor="email">Email</label><input id="email" className="answer-input" type="email" autoComplete="email" required value={email} onChange={e => setEmail(e.target.value)} disabled={busy}/>
            <label htmlFor="password">Password</label><input id="password" className="answer-input" type="password" autoComplete={creating ? 'new-password' : 'current-password'} required minLength={6} value={password} onChange={e => setPassword(e.target.value)} disabled={busy}/>
            {error && <p className="error" role="alert">{error}</p>}
            {message && <p role="status">{message}</p>}
            <button className="primary" disabled={busy}>{busy ? 'Please wait…' : creating ? 'Create account' : 'Sign in'}</button>
          </form>
          <div className="auth-options"><button className="text-button" disabled={busy} onClick={() => { setCreating(!creating); setError(''); setMessage('') }}>{creating ? 'Back to sign in' : 'Create account'}</button>
          {!creating && <button className="text-button" disabled={busy || !email.trim()} onClick={() => void authenticate('reset')}>Reset password</button>}</div>
        </>}
      </main>
    </>}
  </>
}
