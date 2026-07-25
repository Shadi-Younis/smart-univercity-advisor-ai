import { createContext } from 'react'
import type { AuthUser } from '../types/auth'

export type AuthStatus =
  | 'loading'
  | 'authenticated'
  | 'unauthenticated'
  | 'unavailable'

export type Auth = {
  user: AuthUser | null
  token: string | null
  isAuthenticated: boolean
  status: AuthStatus
  validationError: string
  login: (token: string, user: AuthUser) => void
  logout: () => void
  retryValidation: () => void
}

export const AuthContextInstance = createContext<Auth | null>(null)
