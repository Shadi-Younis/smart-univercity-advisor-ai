import RegisterPage from './pages/RegisterPage'
import './App.css'

export default function App() {
  if (window.location.pathname === '/register') return <RegisterPage />

  return (
    <main className="auth-shell">
      <section className="auth-card">
        <h1>Smart University Advisor</h1>
        <p>Create an account to begin planning your studies.</p>
        <a href="/register">Create an account</a>
      </section>
    </main>
  )
}