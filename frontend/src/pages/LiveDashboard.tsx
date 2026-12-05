import React, { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { dashboardService, DashboardSummaryResponse } from '../services/dashboardService'

const STATUS_BADGE: Record<string, string> = {
  LIVE: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40',
  DELAYED: 'bg-amber-500/20 text-amber-300 border-amber-500/40',
  STALE: 'bg-orange/20 text-orange border-orange/40',
  UNAVAILABLE: 'bg-red-500/20 text-red-300 border-red-500/40',
}

const REGIONS = [
  { id: 'all_india', name: 'All India' },
  { id: 'north', name: 'North India (Delhi-NCR / Punjab)' },
  { id: 'west', name: 'West India (Maharashtra / Gujarat)' },
  { id: 'central', name: 'Central India (MP / Chhattisgarh)' },
  { id: 'east', name: 'East India (Bengal / Odisha)' },
  { id: 'south', name: 'South India (Karnataka / Telangana)' },
]

const LiveDashboard: React.FC = () => {
  const [region, setRegion] = useState('all_india')
  const [source, setSource] = useState('VIIRS_NOAA20_NRT')
  const [summary, setSummary] = useState<DashboardSummaryResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadData = useCallback(async (isManual = false) => {
    if (isManual) setRefreshing(true)
    try {
      const data = await dashboardService.getSummary(region, source)
      setSummary(data)
      setError(null)
    } catch (err: any) {
      setError(err?.message || 'Failed to fetch live environmental intelligence')
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [region, source])

  useEffect(() => {
    loadData()
    // 5-minute auto-refresh when tab is visible (FIRMS/OpenAQ polling cadence)
    const id = window.setInterval(() => {
      if (document.visibilityState === 'visible') {
        loadData(false)
      }
    }, 300000)
    return () => window.clearInterval(id)
  }, [loadData])

  return (
    <div className="space-y-6">
      {/* Header Controls */}
      <div className="bg-card border border-border rounded-xl p-4 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold">Live Environmental Intelligence</h1>
          <p className="text-xs text-muted mt-0.5">
            Real-time NASA FIRMS, OpenAQ v3, and Open-Meteo integration •{' '}
            {summary?.refreshed_at ? `Last refresh: ${new Date(summary.refreshed_at).toLocaleString()}` : 'Connecting...'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <select
            value={region}
            onChange={(e) => setRegion(e.target.value)}
            className="bg-navy border border-border rounded px-3 py-1.5"
          >
            {REGIONS.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name}
              </option>
            ))}
          </select>

          <select
            value={source}
            onChange={(e) => setSource(e.target.value)}
            className="bg-navy border border-border rounded px-3 py-1.5"
          >
            <option value="VIIRS_NOAA20_NRT">VIIRS NOAA-20 NRT</option>
            <option value="VIIRS_NOAA21_NRT">VIIRS NOAA-21 NRT</option>
            <option value="VIIRS_SNPP_NRT">VIIRS SNPP NRT</option>
            <option value="MODIS_NRT">MODIS NRT</option>
          </select>

          <button
            onClick={() => loadData(true)}
            disabled={refreshing}
            className="px-3 py-1.5 rounded bg-cyan/20 hover:bg-cyan/30 border border-cyan/50 text-cyan font-semibold disabled:opacity-50"
          >
            {refreshing ? 'Refreshing...' : 'Refresh Live Data'}
          </button>
        </div>
      </div>

      {error && !summary && (
        <div className="bg-alertRed/15 border border-alertRed/40 rounded-lg p-4 text-xs text-alertRed">
          {error}
        </div>
      )}

      {loading && !summary ? (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
          {[1, 2, 3, 4, 5].map((n) => (
            <div key={n} className="h-24 bg-card border border-border rounded-lg animate-pulse" />
          ))}
        </div>
      ) : summary ? (
        <>
          {/* 5 Main KPI Cards */}
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            <div className="bg-card border border-border rounded-lg p-4">
              <div className="text-xs text-muted">Active Fire Detections</div>
              <div className="text-2xl font-bold text-fire mt-1">{summary.kpis.active_fire_detections}</div>
              <div className="text-[11px] text-muted mt-1">{source}</div>
            </div>
            <div className="bg-card border border-border rounded-lg p-4">
              <div className="text-xs text-muted">Detected Fire Clusters</div>
              <div className="text-2xl font-bold text-orange mt-1">{summary.kpis.detected_fire_clusters}</div>
              <div className="text-[11px] text-muted mt-1">DBSCAN Clustered</div>
            </div>
            <div className="bg-card border border-border rounded-lg p-4">
              <div className="text-xs text-muted">Available AQ Stations</div>
              <div className="text-2xl font-bold text-cyan mt-1">{summary.kpis.available_aq_stations}</div>
              <div className="text-[11px] text-muted mt-1">OpenAQ v3</div>
            </div>
            <div className="bg-card border border-border rounded-lg p-4">
              <div className="text-xs text-muted">PM2.5 Anomaly Count</div>
              <div className="text-2xl font-bold text-yellow-300 mt-1">{summary.kpis.pm25_anomaly_count}</div>
              <div className="text-[11px] text-muted mt-1">Isolation Forest</div>
            </div>
            <div className="bg-card border border-border rounded-lg p-4">
              <div className="text-xs text-muted">Priority Incidents</div>
              <div className="text-2xl font-bold text-alertRed mt-1">
                {summary.kpis.investigation_priority_incidents}
              </div>
              <div className="text-[11px] text-muted mt-1">Level 3+ Investigation</div>
            </div>
          </div>

          {/* Provider Connectivity & Freshness Strip */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {[
              { name: 'NASA FIRMS', info: summary.providers.nasa_firms },
              { name: 'OpenAQ v3', info: summary.providers.openaq },
            ].map((p) => (
              <div key={p.name} className="bg-card border border-border rounded-xl p-4 text-xs space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-sm">{p.name}</span>
                  <span
                    className={`px-2 py-0.5 rounded border text-[11px] font-semibold ${
                      STATUS_BADGE[p.info.status] || STATUS_BADGE.UNAVAILABLE
                    }`}
                  >
                    {p.info.status}
                  </span>
                </div>
                <div className="flex justify-between text-muted">
                  <span>Latest Observation:</span>
                  <span className="font-mono text-white">
                    {p.info.latest_observation_at
                      ? new Date(p.info.latest_observation_at).toLocaleString()
                      : 'Not available'}
                  </span>
                </div>
                <div className="flex justify-between text-muted">
                  <span>Backend Fetch:</span>
                  <span className="font-mono">
                    {p.info.last_fetched_at ? new Date(p.info.last_fetched_at).toLocaleTimeString() : '—'}
                  </span>
                </div>
                {p.info.error && <div className="text-alertRed text-[11px] pt-1">{p.info.error}</div>}
                {p.info.attribution && (
                  <div className="text-[11px] text-muted pt-1">
                    <a
                      href={p.info.attribution_url}
                      target="_blank"
                      rel="noreferrer"
                      className="text-cyan hover:underline"
                    >
                      {p.info.attribution}
                    </a>
                  </div>
                )}
              </div>
            ))}
          </div>

          {/* Investigation-Priority Incidents & Live Alerts */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <section className="bg-card border border-border rounded-xl p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold uppercase tracking-wider text-mutedLight">
                  Investigation-Priority Incidents ({summary.incidents.length})
                </h2>
                <Link to="/map" className="text-xs text-cyan hover:underline">
                  View on Map →
                </Link>
              </div>
              {summary.incidents.length === 0 ? (
                <p className="text-xs text-muted py-4">
                  No fire hotspot clusters detected in this region for the selected satellite pass.
                </p>
              ) : (
                <div className="space-y-2.5 max-h-96 overflow-y-auto">
                  {summary.incidents.slice(0, 10).map((inc) => (
                    <div key={inc.id} className="bg-navy/70 border border-border rounded-lg p-3.5 text-xs space-y-1.5">
                      <div className="flex items-center justify-between">
                        <span className="font-bold text-white">
                          Cluster #{inc.cluster_id} ({inc.detection_count} detections)
                        </span>
                        <span className="font-mono text-cyan font-semibold">
                          L{inc.severity_level} {inc.severity_label} • {inc.priority_score.toFixed(1)}/100
                        </span>
                      </div>
                      <p className="text-mutedLight">{inc.explanation}</p>
                      <div className="flex flex-wrap gap-3 text-[11px] text-muted pt-1">
                        <span>PM2.5: {inc.pm25 != null ? `${inc.pm25} µg/m³` : 'Not available'}</span>
                        <span>Wind: {inc.wind_speed_10m != null ? `${inc.wind_speed_10m} km/h` : 'Not available'}</span>
                        <span>Alignment: {inc.wind_alignment.replace('_', ' ')}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>

            <section className="bg-card border border-border rounded-xl p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold uppercase tracking-wider text-mutedLight">
                  Live Intelligence Alerts ({summary.alerts.length})
                </h2>
                <Link to="/alerts" className="text-xs text-cyan hover:underline">
                  Open Alert Centre →
                </Link>
              </div>
              {summary.alerts.length === 0 ? (
                <p className="text-xs text-muted py-4">No active alerts for the current region.</p>
              ) : (
                <div className="space-y-2.5 max-h-96 overflow-y-auto">
                  {summary.alerts.slice(0, 10).map((al) => (
                    <div key={al.id} className="bg-navy/70 border border-border rounded-lg p-3.5 text-xs space-y-1">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-orange">{al.category}</span>
                        <span className="px-2 py-0.5 rounded bg-card border border-border text-[11px]">
                          {al.priority}
                        </span>
                      </div>
                      <p className="text-mutedLight">{al.explanation}</p>
                      <div className="text-[11px] text-muted">
                        Location: {al.location} • Source: {al.data_source}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>
        </>
      ) : null}
    </div>
  )
}

export default LiveDashboard
