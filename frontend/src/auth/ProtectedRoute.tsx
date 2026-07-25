import { Navigate, Outlet } from 'react-router-dom'
import { useAuth } from './useAuth'
import AuthValidationState from './AuthValidationState'

export default function ProtectedRoute() {
  const { isAuthenticated, status } = useAuth()

  if (status === 'loading' || status === 'unavailable') {
    return <AuthValidationState />
  }

  return isAuthenticated ? <Outlet /> : <Navigate to="/login" replace />
}
