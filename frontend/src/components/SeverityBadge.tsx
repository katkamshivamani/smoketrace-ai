import React from 'react'

interface Props {
  level: number
  label?: string
}

const LEVEL_STYLES: Record<number, { bg: string; text: string; border: string; name: string }> = {
  1: { bg: 'bg-emerald-500/15', text: 'text-emerald-300', border: 'border-emerald-500/40', name: 'Normal' },
  2: { bg: 'bg-yellow-500/15', text: 'text-yellow-300', border: 'border-yellow-500/40', name: 'Elevated' },
  3: { bg: 'bg-orange/20', text: 'text-orange', border: 'border-orange/50', name: 'High' },
  4: { bg: 'bg-red-500/20', text: 'text-red-300', border: 'border-red-500/60', name: 'Critical' },
}

export const SeverityBadge: React.FC<Props> = ({ level, label }) => {
  const style = LEVEL_STYLES[level] || LEVEL_STYLES[1]
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border ${style.bg} ${style.text} ${style.border}`}
    >
      <span className="w-1.5 h-1.5 rounded-full bg-current" />
      L{level} {label || style.name}
    </span>
  )
}
