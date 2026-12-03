import { createContext, useContext } from 'react'

export type User = { id: number; username: string; role: 'admin' | 'viewer'; is_active: boolean; created_at: string }
export type Session = { token: string; user: User }
export type AuthValue = {
  session: Session | null
  login: (username: string, password: string) => Promise<void>
  logout: () => void
  request: (path: string, options?: RequestInit) => Promise<Response>
}

export const AuthContext = createContext<AuthValue | null>(null)

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('AuthProvider is required')
  return context
}