import React, { useEffect, useState } from 'react'
import { LiveAlert, incidentService } from '../services/incidentService'

const LiveAlerts: React.FC = () => {
  const [region, setRegion] = useState('all_india')
  const [alerts, setAlerts] = useState<LiveAlert[]>([])
  const [acknowledged, setAcknowledged] = useState<Set<string>>(new Set())
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    incidentService
      .getAlerts(region)
      .then((r) => setAlerts(r.alerts || []))
      .finally(() => setLoading(false))
  }, [region])

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Live Environmental Alert System</h1>
          <p className="text-xs text-muted mt-1">
            Generated from actual NASA FIRMS, OpenAQ, and Open-Meteo outputs. Correlation never proves causation.
          </p>
        </div>
        <select value={region} onChange={(e) => setRegion(e.target.value)} className="bg-card border border-border rounded px-3 py-1.5 text-xs">
          <option value="all_india">All India</option>
          <option value="north">North India</option>
          <option value="west">West India</option>
          <option value="central">Central India</option>
          <option value="east">East India</option>
          <option value="south">South India</option>
        </select>
      </div>

      {loading ? (
        <div className="text-muted py-12 text-center">Evaluating live alerts...</div>
      ) : alerts.length === 0 ? (
        <div className="bg-card border border-border rounded-xl p-8 text-center text-xs text-muted">
          No active alerts in this region.
        </div>
      ) : (
        <div className="space-y-3">
          {alerts.map((a) => {
            const isAck = acknowledged.has(a.id)
            return (
              <div
                key={a.id}
                className={`bg-card border rounded-xl p-4 flex flex-wrap items-start justify-between gap-4 text-xs ${
                  isAck ? 'border-border opacity-60' : 'border-orange/60'
                }`}
              >
                <div className="space-y-1 flex-1">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-orange">{a.category}</span>
                    <span className="px-2 py-0.5 rounded bg-navy border border-border">{a.priority}</span>
                    {isAck && <span className="text-green font-semibold">ACKNOWLEDGED</span>}
                  </div>
                  <p className="text-mutedLight">{a.explanation}</p>
                  <div className="text-[11px] text-muted pt-1">
                    Location: {a.location} • Source: {a.data_source} • Observed:{' '}
                    {a.observation_time ? new Date(a.observation_time).toLocaleString() : 'N/A'}
                  </div>
                </div>
                {!isAck && (
                  <button
                    onClick={() => setAcknowledged((prev) => new Set(prev).add(a.id))}
                    className="px-3 py-1.5 rounded bg-navy border border-border hover:border-cyan"
                  >
                    Acknowledge
                  </button>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

export default LiveAlerts
