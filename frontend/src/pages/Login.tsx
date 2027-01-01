import { useState } from 'react'
import { api } from '../api/client'
import { setToken } from '../api/auth'
import { navigate } from '../App'

export default function Login() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const data = await api<{ access_token: string; token_type: string }>(
        '/auth/login-json',
        { method: 'POST', body: JSON.stringify({ email, password }) },
      )
      setToken(data.access_token)
      navigate('/')
    } catch (err: any) {
      setError(err.message || 'Login failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="login-wrap">
      <div className="login-card">
        <h2>FacadeFlow</h2>
        {error && <div className="alert alert-error">{error}</div>}
        <form className="login-form" onSubmit={handleSubmit}>
          <div className="field">
            <label>Email</label>
            <input
              required
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
          <div className="field">
            <label>Password</label>
            <input
              required
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
          <button className="btn btn-primary" disabled={loading}>
            {loading ? 'Signing in...' : 'Sign in'}
          </button>
          <div className="login-actions">
            <small>Demo: admin@example.com / admin123</small>
          </div>
        </form>
      </div>
    </div>
  )
}
