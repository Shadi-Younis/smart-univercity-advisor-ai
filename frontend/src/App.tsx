import RegisterPage from './pages/RegisterPage'
import LoginPage from './pages/LoginPage'
import { useAuth } from './auth/AuthContext'
import './App.css'

function Dashboard() {
  const { user, logout } = useAuth()

  return (
    <main className="auth-shell">
      <section className="auth-card">
        <h1>Welcome, {user?.name}</h1>
        <p>Your student ID: {user?.student_id ?? 'Not assigned'}</p>
        <button
          onClick={() => {
            logout()
            window.location.href = '/login'
          }}
        >
          Logout
        </button>
      </section>
    </main>
  )
}

export default function App() {
  const { isAuthenticated } = useAuth()
  const path = window.location.pathname

  if (['/dashboard', '/chat', '/profile'].includes(path)) {
    return isAuthenticated ? <Dashboard /> : <LoginPage />
  }

  if (path === '/login') return isAuthenticated ? <Dashboard /> : <LoginPage />
  if (path === '/register') return isAuthenticated ? <Dashboard /> : <RegisterPage />

  return isAuthenticated ? <Dashboard /> : <LoginPage />
}