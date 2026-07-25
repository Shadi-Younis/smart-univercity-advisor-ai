import { useContext } from 'react'
import { AuthContextInstance } from './authState'
import type { Auth } from './authState'

export function useAuth(): Auth {
  const context = useContext(AuthContextInstance)
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}
