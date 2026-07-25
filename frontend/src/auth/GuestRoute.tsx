import { Navigate, Outlet } from 'react-router-dom'
import { useAuth } from './useAuth'
import AuthValidationState from './AuthValidationState'

export default function GuestRoute() {
  const { isAuthenticated, status } = useAuth()

  if (status === 'loading' || status === 'unavailable') {
    return <AuthValidationState />
  }

  return isAuthenticated ? <Navigate to="/profile" replace /> : <Outlet />
}
