import { useState } from 'react'
import type { FormEvent } from 'react'
import { Activity, ArrowRight, Eye, EyeOff, ShieldCheck } from 'lucide-react'
import { useAuth } from './auth'
import './LoginPage.css'

function LoginPage() {
  const { login } = useAuth()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    if (!username.trim() || !password) {
      setError('Enter your username and password.')
      return
    }
    setLoading(true)
    try {
      await login(username.trim(), password)
      setPassword('')
    } catch {
      setError('Unable to sign in. Check your credentials and connection.')
    } finally {
      setLoading(false)
    }
  }

  return <main className="login-page"><div className="login-wrap"><div className="login-brand"><span><Activity size={21} /></span>NetPulse<span className="login-brand-dot">.</span></div><div className="login-card"><div className="login-icon"><ShieldCheck size={22} /></div><p className="login-eyebrow">NETWORK OPERATIONS</p><h1>Sign in to NetPulse</h1><p className="login-subtitle">Access your device inventory and alerts.</p><form onSubmit={submit}>{error && <div className="login-error" role="alert">{error}</div>}<label htmlFor="login-username">Username</label><input id="login-username" autoComplete="username" value={username} onChange={(event) => setUsername(event.target.value)} disabled={loading} /><label htmlFor="login-password">Password</label><div className="password-field"><input id="login-password" type={showPassword ? 'text' : 'password'} autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} disabled={loading} /><button type="button" title={showPassword ? 'Hide password' : 'Show password'} aria-label={showPassword ? 'Hide password' : 'Show password'} onClick={() => setShowPassword(!showPassword)}>{showPassword ? <EyeOff size={17} /> : <Eye size={17} />}</button></div><button className="login-submit" type="submit" disabled={loading}>{loading ? 'Signing in...' : 'Sign in'} <ArrowRight size={16} /></button></form></div><div className="login-footer"><span>NETPULSE / NETWORK OPERATIONS</span><span>Secure access</span></div></div></main>
}

export default LoginPage