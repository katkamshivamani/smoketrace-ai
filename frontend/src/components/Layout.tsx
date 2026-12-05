import React from 'react'
import { Link, useLocation } from 'react-router-dom'
import { AuthUser } from '../pages/LoginPage'
import { ThemeSwitcher } from './ThemeSwitcher'

interface LayoutProps {
  children: React.ReactNode
  user: AuthUser
  onLogout: () => void
}

const NAV_ITEMS = [
  { path: '/', label: 'Dashboard' },
  { path: '/map', label: 'Live Map' },
  { path: '/fires', label: 'Fire Intelligence' },
  { path: '/air-quality', label: 'Air Quality' },
  { path: '/alerts', label: 'Alerts' },
  { path: '/incidents', label: 'Incidents' },
  { path: '/system', label: 'System & Logs' },
  { path: '/about', label: 'About' },
]

export const Layout: React.FC<LayoutProps> = ({ children, user, onLogout }) => {
  const location = useLocation()

  return (
    <div className="min-h-screen flex flex-col bg-navy">
      <header className="bg-card/90 backdrop-blur-md border-b border-border sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <Link to="/" className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-orange-500 to-cyan-500 flex items-center justify-center text-xs font-extrabold text-white shadow-sm">
              ST
            </div>
            <div>
              <div className="text-base font-bold tracking-tight leading-tight">SmokeTrace AI</div>
              <div className="text-[11px] text-muted leading-tight">Environmental Hazard Intelligence</div>
            </div>
          </Link>

          <div className="flex items-center gap-3 text-xs">
            <ThemeSwitcher />
            <span className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-600 dark:text-emerald-300 font-semibold">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
              LIVE
            </span>
            <div className="hidden md:flex flex-col text-right leading-tight">
              <span className="font-semibold">{user.name}</span>
              <span className="text-[10px] text-muted">{user.role}</span>
            </div>
            <a href="/docs" target="_blank" rel="noreferrer" className="text-muted hover:text-cyan transition-colors">
              API Docs
            </a>
            <button
              onClick={onLogout}
              data-testid="logout-btn"
              className="px-3 py-1.5 rounded-lg bg-navy hover:bg-rose-500/15 border border-border hover:border-rose-500/40 text-mutedLight hover:text-rose-500 font-medium transition-colors"
            >
              Sign Out
            </button>
          </div>
        </div>

        <nav className="border-t border-border bg-navy/70 overflow-x-auto">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 flex items-center gap-1 h-11">
            {NAV_ITEMS.map((item) => {
              const active =
                item.path === '/' ? location.pathname === '/' : location.pathname.startsWith(item.path)
              return (
                <Link
                  key={item.path}
                  to={item.path}
                  className={`px-3 py-1.5 rounded-lg text-xs font-medium whitespace-nowrap transition-all ${
                    active
                      ? 'bg-card text-fire border border-border shadow-sm'
                      : 'text-muted hover:text-mutedLight hover:bg-card/60'
                  }`}
                >
                  {item.label}
                </Link>
              )
            })}
          </div>
        </nav>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6">{children}</main>

      <footer className="border-t border-border bg-card/70 py-3 px-6 text-center text-xs text-muted">
        SmokeTrace AI • Data sources: NASA FIRMS, OpenAQ v3. Correlation does not prove causation.
      </footer>
    </div>
  )
}
