import React, { useCallback, useEffect, useState } from 'react'
import { API_BASE, v1Client } from '../services/fireService'

const SystemDiagnosticsPage: React.FC = () => {
  const [report, setReport] = useState<any>(null)
  const [probing, setProbing] = useState(false)
  const [loading, setLoading] = useState(true)

  const loadDiagnostics = useCallback(async () => {
    try {
      const res = await v1Client.get('/diagnostics')
      setReport(res.data)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadDiagnostics()
  }, [loadDiagnostics])

  const handleProbe = async () => {
    setProbing(true)
    try {
      const res = await v1Client.post('/diagnostics/probe')
      setReport(res.data)
    } finally {
      setProbing(false)
    }
  }

  if (loading && !report) {
    return <div className="text-slate-400 py-12 text-center">Loading system diagnostics &amp; 3-hour logs...</div>
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Pipeline Diagnostics &amp; 3-Hour Logs</h1>
          <p className="text-xs text-slate-400 mt-1">
            Live `.env` API health check, past 3-hour interval telemetry, and downloadable pipeline logs.
          </p>
        </div>

        <div className="flex flex-wrap gap-2 text-xs">
          <button
            onClick={handleProbe}
            disabled={probing}
            data-testid="run-probe-btn"
            className="px-3.5 py-2 rounded-lg bg-gradient-to-r from-orange-500 to-cyan-500 text-white font-semibold hover:opacity-95 disabled:opacity-50"
          >
            {probing ? 'Probing APIs...' : 'Run Live API Probe'}
          </button>
          <a
            href={`${API_BASE}/v1/logs/download?format=csv`}
            download="smoketrace_pipeline_log.csv"
            data-testid="download-csv-btn"
            className="px-3.5 py-2 rounded-lg bg-slate-800 border border-slate-700 hover:border-cyan-400 text-cyan-300 font-semibold"
          >
            Download Log (CSV)
          </a>
          <a
            href={`${API_BASE}/v1/logs/download?format=json`}
            download="smoketrace_pipeline_log.json"
            className="px-3.5 py-2 rounded-lg bg-slate-800 border border-slate-700 hover:border-cyan-400 text-slate-200 font-semibold"
          >
            Download Log (JSON)
          </a>
        </div>
      </div>

      {/* 1. Pipeline .env & API Health */}
      <section className="bg-slate-900/80 border border-slate-800 rounded-xl p-5 space-y-3">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
          Pipeline `.env` &amp; API Key Health
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
          {Object.entries(report?.env_health || {}).map(([key, info]: [string, any]) => (
            <div key={key} className="bg-slate-950/70 border border-slate-800 rounded-lg p-4 space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="font-mono font-bold text-white">{key}</span>
                <span
                  className={`px-2 py-0.5 rounded text-[11px] font-semibold ${
                    info.configured
                      ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
                      : 'bg-rose-500/15 text-rose-300 border border-rose-500/30'
                  }`}
                >
                  {info.configured ? `CONFIGURED (${info.length} chars)` : 'MISSING'}
                </span>
              </div>
              <p className="text-slate-400 text-[11px]">{info.note}</p>
            </div>
          ))}
        </div>
      </section>

      {/* 3. Past 3-Hour Interval Telemetry */}
      <section className="bg-slate-900/80 border border-slate-800 rounded-xl p-5 space-y-3">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
          Past 3-Hour Interval Data
        </h2>
        {(report?.intervals_3h || []).length === 0 ? (
          <p className="text-xs text-slate-400">
            No 3-hour interval records yet. Click <strong>Run Live API Probe</strong> above to record live telemetry.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-950/70 text-slate-400 uppercase border-b border-slate-800">
                <tr>
                  <th className="p-3">3-Hour Window (UTC)</th>
                  <th className="p-3">API Calls</th>
                  <th className="p-3">FIRMS Detections</th>
                  <th className="p-3">OpenAQ Records</th>
                  <th className="p-3">Errors</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {report.intervals_3h.map((row: any) => (
                  <tr key={row.interval}>
                    <td className="p-3 font-mono text-cyan-300">{row.interval}</td>
                    <td className="p-3 font-mono">{row.total_calls}</td>
                    <td className="p-3 font-mono text-orange-400">{row.firms_records}</td>
                    <td className="p-3 font-mono text-cyan-400">{row.openaq_records}</td>
                    <td className="p-3 font-mono text-rose-400">{row.errors}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* 4. Pipeline Execution Log */}
      <section className="bg-slate-900/80 border border-slate-800 rounded-xl p-5 space-y-3">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
          Recent Pipeline Execution Log ({report?.logs?.length || 0})
        </h2>
        <div className="overflow-x-auto max-h-80">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-950/70 text-slate-400 uppercase border-b border-slate-800">
              <tr>
                <th className="p-2.5">Logged At</th>
                <th className="p-2.5">Provider</th>
                <th className="p-2.5">Status</th>
                <th className="p-2.5">Records</th>
                <th className="p-2.5">Latency</th>
                <th className="p-2.5">Delay (hrs)</th>
                <th className="p-2.5">Details / Error</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {(report?.logs || []).map((l: any) => (
                <tr key={l.id}>
                  <td className="p-2.5 font-mono text-[11px]">{new Date(l.logged_at).toLocaleString()}</td>
                  <td className="p-2.5 font-semibold">{l.provider}</td>
                  <td className="p-2.5 font-semibold">{l.status}</td>
                  <td className="p-2.5 font-mono">{l.records_count}</td>
                  <td className="p-2.5 font-mono">{l.latency_ms != null ? `${l.latency_ms} ms` : '—'}</td>
                  <td className="p-2.5 font-mono">{l.delay_hours != null ? `${l.delay_hours}h` : '—'}</td>
                  <td className="p-2.5 text-slate-400">{l.error || l.details || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  )
}

export default SystemDiagnosticsPage
