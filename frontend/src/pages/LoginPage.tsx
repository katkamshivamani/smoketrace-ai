import React, { useState } from 'react'
import { ThemeSwitcher } from '../components/ThemeSwitcher'

export interface AuthUser {
  name: string
  email: string
  role: string
}

interface LoginPageProps {
  onLogin: (user: AuthUser) => void
}

const LoginPage: React.FC<LoginPageProps> = ({ onLogin }) => {
  const [email, setEmail] = useState('analyst@smoketrace.ai')
  const [password, setPassword] = useState('••••••••••••')
  const [role, setRole] = useState('Environmental Analyst')
  const [error, setError] = useState<string | null>(null)

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!email.trim() || !password.trim()) {
      setError('Please enter both Operator Email and Password.')
      return
    }
    const namePart = email.split('@')[0].replace(/[._-]/g, ' ')
    const displayName = namePart.charAt(0).toUpperCase() + namePart.slice(1)
    onLogin({ name: displayName, email: email.trim(), role })
  }

  return (
    <div className="min-h-screen flex items-center justify-center px-4 py-12 relative overflow-hidden bg-navy">
      <div className="absolute top-5 right-5 z-10">
        <ThemeSwitcher />
      </div>

      <div className="relative w-full max-w-md bg-card border border-border rounded-2xl shadow-xl p-8 space-y-6">
        {/* Brand Header */}
        <div className="flex flex-col items-center text-center space-y-3">
          <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-orange-500 to-rose-500 p-[1px] shadow-lg shadow-orange-500/25">
            <div className="w-full h-full rounded-2xl bg-slate-950 flex items-center justify-center text-xl font-extrabold bg-gradient-to-r from-orange-400 to-cyan-300 bg-clip-text text-transparent">
              ST
            </div>
          </div>
          <div>
            <h1 className="text-2xl font-extrabold tracking-tight text-white">SmokeTrace AI</h1>
            <p className="text-xs text-slate-400 mt-1">
              Environmental Hazard &amp; Smoke-Plume Intelligence Platform
            </p>
          </div>
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-[11px] font-medium text-emerald-300">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
            NASA FIRMS • OpenAQ v3 Ready
          </div>
        </div>

        {error && (
          <div className="bg-rose-500/15 border border-rose-500/40 text-rose-300 text-xs rounded-lg px-3 py-2">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4 text-xs">
          <div>
            <label className="block text-slate-300 font-medium mb-1.5">Operator Email</label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="analyst@smoketrace.ai"
              className="w-full bg-slate-950/80 border border-slate-700 focus:border-cyan-400 focus:outline-none rounded-lg px-3.5 py-2.5 text-white transition-colors"
              required
            />
          </div>

          <div>
            <label className="block text-slate-300 font-medium mb-1.5">Access Passcode</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter passcode"
              className="w-full bg-slate-950/80 border border-slate-700 focus:border-cyan-400 focus:outline-none rounded-lg px-3.5 py-2.5 text-white transition-colors"
              required
            />
          </div>

          <div>
            <label className="block text-slate-300 font-medium mb-1.5">Command Role</label>
            <select
              value={role}
              onChange={(e) => setRole(e.target.value)}
              className="w-full bg-slate-950/80 border border-slate-700 focus:border-cyan-400 focus:outline-none rounded-lg px-3.5 py-2.5 text-white transition-colors"
            >
              <option value="Environmental Analyst">Environmental Analyst</option>
              <option value="Incident Commander">Incident Commander</option>
              <option value="City Responder">City Responder</option>
            </select>
          </div>

        <button
          type="submit"
          data-testid="login-submit-btn"
          className="btn-primary-gradient w-full py-2.5 rounded-lg font-semibold text-sm text-white bg-gradient-to-r from-orange-500 to-cyan-600 hover:opacity-95 shadow-sm transition-all"
        >
          Sign In
        </button>
        </form>
      </div>
    </div>
  )
}

export default LoginPage
