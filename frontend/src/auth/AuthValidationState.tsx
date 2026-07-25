import { useAuth } from './useAuth'
import LoadingState from '../components/LoadingState'
import ErrorMessage from '../components/ErrorMessage'

export default function AuthValidationState() {
  const { status, validationError, retryValidation, logout } = useAuth()

  if (status === 'loading') {
    return (
      <main className="auth-shell">
        <div className="auth-card">
          <LoadingState label="Validating your session..." />
        </div>
      </main>
    )
  }

  return (
    <main className="auth-shell">
      <div className="auth-card">
        <h1>Unable to restore your session</h1>
        <ErrorMessage
          message={
            validationError ||
            'The backend is unavailable. Check that it is running, then try again.'
          }
          onRetry={retryValidation}
        />
        <button type="button" className="secondary-button" onClick={logout}>
          Return to login
        </button>
      </div>
    </main>
  )
}
