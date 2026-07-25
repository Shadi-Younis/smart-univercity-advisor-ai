import {
  useEffect,
  useMemo,
  useState,
} from 'react'
import type { ReactNode } from 'react'
import { ApiError } from '../services/api'
import { getProfile } from '../services/studentApi'
import type { AuthUser } from '../types/auth'
import { AuthContextInstance } from './authState'
import type { Auth, AuthStatus } from './authState'

type StoredAuth = {
  token: string
  user: AuthUser
}

const STORAGE_KEY = 'sua_auth'

function clearStoredAuth() {
  try {
    sessionStorage.removeItem(STORAGE_KEY)
  } catch {
    // In-memory logout still succeeds when browser storage is unavailable.
  }
  try {
    localStorage.removeItem(STORAGE_KEY)
  } catch {
    // Legacy storage cleanup is best-effort.
  }
}

function isStoredAuth(value: unknown): value is StoredAuth {
  if (!value || typeof value !== 'object') return false
  const candidate = value as Partial<StoredAuth>
  return (
    typeof candidate.token === 'string' &&
    candidate.token.length > 0 &&
    Boolean(candidate.user) &&
    typeof candidate.user?.id === 'number' &&
    typeof candidate.user?.name === 'string' &&
    typeof candidate.user?.email === 'string' &&
    typeof candidate.user?.role === 'string' &&
    (candidate.user?.student_id === null ||
      typeof candidate.user?.student_id === 'number')
  )
}

function readStoredAuth(): StoredAuth | null {
  try {
    localStorage.removeItem(STORAGE_KEY)
  } catch {
    // A blocked legacy store must not prevent session restoration.
  }

  try {
    const parsed: unknown = JSON.parse(
      sessionStorage.getItem(STORAGE_KEY) ?? 'null',
    )
    if (isStoredAuth(parsed)) return parsed
    sessionStorage.removeItem(STORAGE_KEY)
    return null
  } catch {
    try {
      sessionStorage.removeItem(STORAGE_KEY)
    } catch {
      // Invalid or inaccessible session data is treated as signed out.
    }
    return null
  }
}

function writeStoredAuth(value: StoredAuth) {
  try {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(value))
  } catch {
    // Authentication still works in memory if browser storage is unavailable.
  }
  try {
    localStorage.removeItem(STORAGE_KEY)
  } catch {
    // Legacy storage cleanup is best-effort.
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<StoredAuth | null>(readStoredAuth)
  const [status, setStatus] = useState<AuthStatus>(() =>
    state ? 'loading' : 'unauthenticated',
  )
  const [validationError, setValidationError] = useState('')

  useEffect(() => {
    if (status !== 'loading' || !state) return

    let active = true
    const candidate = state

    async function validateStoredSession() {
      const studentId = candidate.user.student_id
      if (studentId === null || studentId === undefined) {
        clearStoredAuth()
        if (active) {
          setState(null)
          setStatus('unauthenticated')
        }
        return
      }

      try {
        const profile = await getProfile(studentId, candidate.token)
        if (!active) return

        const validated = {
          token: candidate.token,
          user: {
            ...candidate.user,
            id: profile.user_id,
            name: profile.name,
            email: profile.email,
            student_id: profile.student_id,
          },
        }
        writeStoredAuth(validated)
        setState(validated)
        setValidationError('')
        setStatus('authenticated')
      } catch (error) {
        if (!active) return

        if (
          error instanceof ApiError &&
          (error.status === 401 || error.status === 403)
        ) {
          clearStoredAuth()
          setState(null)
          setValidationError('')
          setStatus('unauthenticated')
          return
        }

        setValidationError(
          error instanceof ApiError && error.status === 0
            ? 'The backend is unavailable. Check that it is running, then try again.'
            : 'Unable to validate your session. Please try again.',
        )
        setStatus('unavailable')
      }
    }

    void validateStoredSession()
    return () => {
      active = false
    }
  }, [state, status])

  const value = useMemo<Auth>(
    () => ({
      user: status === 'authenticated' ? (state?.user ?? null) : null,
      token: status === 'authenticated' ? (state?.token ?? null) : null,
      isAuthenticated: status === 'authenticated',
      status,
      validationError,
      login: (token, user) => {
        const next = { token, user }
        writeStoredAuth(next)
        setState(next)
        setValidationError('')
        setStatus('authenticated')
      },
      logout: () => {
        clearStoredAuth()
        setState(null)
        setValidationError('')
        setStatus('unauthenticated')
      },
      retryValidation: () => {
        if (state) {
          setValidationError('')
          setStatus('loading')
        }
      },
    }),
    [state, status, validationError],
  )

  return (
    <AuthContextInstance.Provider value={value}>
      {children}
    </AuthContextInstance.Provider>
  )
}
