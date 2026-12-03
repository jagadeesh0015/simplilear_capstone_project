import { useCallback, useState } from 'react'
import type { ReactNode } from 'react'
import { apiFetch } from './api'
import { AuthContext } from './auth'
import type { Session, User } from './auth'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null)
  const token = session?.token

  async function login(username: string, password: string) {
    const response = await apiFetch('/auth/login', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    })
    if (!response.ok) throw new Error('Unable to sign in')
    const result: { access_token: string } = await response.json()
    const profileResponse = await apiFetch('/auth/me', {}, result.access_token)
    if (!profileResponse.ok) throw new Error('Unable to sign in')
    const user: User = await profileResponse.json()
    setSession({ token: result.access_token, user })
  }

  const request = useCallback(async (path: string, options: RequestInit = {}) => {
    if (!token) throw new Error('Not authenticated')
    const response = await apiFetch(path, options, token)
    if (response.status === 401) {
      setSession((current) => current?.token === token ? null : current)
    }
    return response
  }, [token])

  return <AuthContext.Provider value={{ session, login, logout: () => setSession(null), request }}>{children}</AuthContext.Provider>
}