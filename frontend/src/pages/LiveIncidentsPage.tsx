import React, { useEffect, useState } from 'react'
import { v1Client } from '../services/fireService'
import { incidentService, LiveIncident } from '../services/incidentService'

const TIME_SLOTS = [0, 3, 6, 9, 12, 15, 18, 21]

const LiveIncidentsPage: React.FC = () => {
  const [region, setRegion] = useState('all_india')
  const [incidents, setIncidents] = useState<LiveIncident[]>([])
  const [timeLogs, setTimeLogs] = useState<any[]>([])
  const [selectedSlot, setSelectedSlot] = useState<number | null>(null)
  const [selectedSnapshot, setSelectedSnapshot] = useState<any | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    Promise.all([
      incidentService.getIncidents(region),
      v1Client.get('/time-logs', { params: { region, ...(selectedSlot !== null ? { slot_hour: selectedSlot } : {}) } }),
    ])
      .then(([incRes, logRes]) => {
        setIncidents(incRes.incidents || [])
        const logs = logRes.data?.logs || []
        setTimeLogs(logs)
        setSelectedSnapshot(logs[0] || null)
      })
      .finally(() => setLoading(false))
  }, [region, selectedSlot])

  const displayedIncidents = selectedSnapshot ? selectedSnapshot.incidents || [] : incidents

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Live Investigation-Priority Incidents</h1>
          <p className="text-xs text-slate-400 mt-1">
            Generated exclusively from live NASA FIRMS clusters and OpenAQ v3 stations. Stored for 1 week (7 days) at
            3-hour intervals.
          </p>
        </div>

        <select
          value={region}
          onChange={(e) => setRegion(e.target.value)}
          className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs"
        >
          <option value="all_india">All India</option>
          <option value="north">North India</option>
          <option value="west">West India</option>
          <option value="central">Central India</option>
          <option value="east">East India</option>
          <option value="south">South India</option>
        </select>
      </div>

      {/* 1-Week 3-Hour Time-Log Selector (00, 03, 06, 09, 12, 15, 18, 21) */}
      <section className="bg-slate-900/80 border border-slate-800 rounded-xl p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
            1-Week 3-Hour Time Log (00:00 • 03:00 • 06:00 • 09:00 • 12:00 • 15:00 • 18:00 • 21:00 UTC)
          </h2>
          <button
            onClick={() => {
              setSelectedSlot(null)
              setSelectedSnapshot(null)
            }}
            className={`px-2.5 py-1 rounded text-xs font-semibold border ${
              selectedSnapshot === null
                ? 'bg-cyan-500/20 border-cyan-400 text-cyan-300'
                : 'bg-slate-950 border-slate-700 text-slate-400'
            }`}
          >
            Live Now
          </button>
        </div>

        <div className="flex flex-wrap gap-2">
          {TIME_SLOTS.map((hr) => {
            const label = `${String(hr).padStart(2, '0')}:00`
            const active = selectedSlot === hr
            return (
              <button
                key={hr}
                onClick={() => setSelectedSlot(active ? null : hr)}
                className={`px-3 py-1.5 rounded-lg text-xs font-mono border transition-colors ${
                  active
                    ? 'bg-orange-500/20 border-orange-400 text-orange-300'
                    : 'bg-slate-950 border-slate-800 text-slate-400 hover:text-white'
                }`}
              >
                {label}
              </button>
            )
          })}
        </div>

        {timeLogs.length > 0 && (
          <div className="flex gap-2 overflow-x-auto pt-1">
            {timeLogs.map((snap) => (
              <button
                key={snap.id}
                onClick={() => setSelectedSnapshot(snap)}
                className={`px-3 py-2 rounded-lg border text-left text-xs whitespace-nowrap transition-colors ${
                  selectedSnapshot?.id === snap.id
                    ? 'bg-cyan-500/15 border-cyan-400 text-white'
                    : 'bg-slate-950/70 border-slate-800 text-slate-400 hover:border-slate-600'
                }`}
              >
                <div className="font-mono font-bold">
                  {snap.date_str} • {snap.slot_label}
                </div>
                <div className="text-[11px] text-slate-400">
                  {snap.total_detections} fires • {snap.incidents_count} incidents
                </div>
              </button>
            ))}
          </div>
        )}
      </section>

      {loading ? (
        <div className="text-slate-400 py-12 text-center">Loading live incidents...</div>
      ) : displayedIncidents.length === 0 ? (
        <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-8 text-center text-xs text-slate-400">
          No incidents recorded for this region/time slot.
        </div>
      ) : (
        <div className="space-y-3">
          {displayedIncidents.map((inc: LiveIncident) => (
            <div key={inc.id} className="bg-slate-900/80 border border-slate-800 rounded-xl p-4 space-y-2 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <span className="px-2.5 py-0.5 rounded-full bg-orange-500/15 border border-orange-500/40 text-orange-300 font-semibold">
                    L{inc.severity_level} {inc.severity_label}
                  </span>
                  <span className="font-bold text-sm text-white">
                    Cluster #{inc.cluster_id} ({inc.detection_count} detections)
                  </span>
                </div>
                <span className="font-mono text-cyan-300 font-semibold">
                  Priority {inc.priority_score.toFixed(1)} / 100
                </span>
              </div>
              <p className="text-slate-300">{inc.explanation}</p>
              <div className="flex flex-wrap gap-4 text-[11px] text-slate-400 pt-1">
                <span>
                  Coords: {inc.latitude.toFixed(4)}, {inc.longitude.toFixed(4)}
                </span>
                <span>Max FRP: {inc.maximum_frp != null ? `${inc.maximum_frp} MW` : 'Not reported'}</span>
                <span>PM2.5: {inc.pm25 != null ? `${inc.pm25} µg/m³` : 'Not available'}</span>
                <span>Distance to AQ: {inc.distance_km != null ? `${inc.distance_km} km` : 'No station <150 km'}</span>
                <span>
                  Observed: {inc.fire_observation_time ? new Date(inc.fire_observation_time).toLocaleString() : 'N/A'}
                </span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export default LiveIncidentsPage
