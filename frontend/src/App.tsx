import React, { useState } from 'react'
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom'
import { ThemeProvider } from './context/ThemeContext'
import { Layout } from './components/Layout'
import LoginPage, { AuthUser } from './pages/LoginPage'
import LiveDashboard from './pages/LiveDashboard'
import LiveMap from './pages/LiveMap'
import LiveFires from './pages/LiveFires'
import LiveAirQuality from './pages/LiveAirQuality'
import LiveAlerts from './pages/LiveAlerts'
import LiveIncidentsPage from './pages/LiveIncidentsPage'
import SystemDiagnosticsPage from './pages/SystemDiagnosticsPage'
import AboutPage from './pages/AboutPage'

const AUTH_STORAGE_KEY = 'smoketrace_auth_user'

const App: React.FC = () => {
  const [user, setUser] = useState<AuthUser | null>(() => {
    try {
      const raw = localStorage.getItem(AUTH_STORAGE_KEY)
      return raw ? JSON.parse(raw) : null
    } catch {
      return null
    }
  })

  const handleLogin = (loggedInUser: AuthUser) => {
    localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(loggedInUser))
    setUser(loggedInUser)
  }

  const handleLogout = () => {
    localStorage.removeItem(AUTH_STORAGE_KEY)
    setUser(null)
  }

  return (
    <ThemeProvider>
      {!user ? (
        <LoginPage onLogin={handleLogin} />
      ) : (
        <Router>
          <Layout user={user} onLogout={handleLogout}>
            <Routes>
              <Route path="/" element={<LiveDashboard />} />
              <Route path="/map" element={<LiveMap />} />
              <Route path="/fires" element={<LiveFires />} />
              <Route path="/air-quality" element={<LiveAirQuality />} />
              <Route path="/alerts" element={<LiveAlerts />} />
              <Route path="/incidents" element={<LiveIncidentsPage />} />
              <Route path="/system" element={<SystemDiagnosticsPage />} />
              <Route path="/about" element={<AboutPage />} />
            </Routes>
          </Layout>
        </Router>
      )}
    </ThemeProvider>
  )
}

export default App
