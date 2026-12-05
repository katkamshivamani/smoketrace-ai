import React from 'react'
import { ThemeMode, useTheme } from '../context/ThemeContext'

const OPTIONS: Array<{ id: ThemeMode; label: string }> = [
  { id: 'system', label: 'System' },
  { id: 'light', label: 'Light' },
  { id: 'dark', label: 'Dark' },
]

export const ThemeSwitcher: React.FC = () => {
  const { mode, setMode } = useTheme()

  return (
    <div
      role="group"
      aria-label="Theme mode"
      className="inline-flex items-center rounded-lg border border-border bg-navy p-0.5 text-[11px]"
    >
      {OPTIONS.map((opt) => {
        const active = mode === opt.id
        return (
          <button
            key={opt.id}
            type="button"
            data-testid={`theme-${opt.id}`}
            onClick={() => setMode(opt.id)}
            className={`px-2.5 py-1 rounded-md font-medium transition-all ${
              active
                ? 'bg-card text-cyan shadow-sm border border-border'
                : 'text-muted hover:text-mutedLight'
            }`}
          >
            {opt.label}
          </button>
        )
      })}
    </div>
  )
}
