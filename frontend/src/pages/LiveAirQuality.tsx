import React, { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { AirQualityResponse, AirQualityStation, airQualityService } from '../services/airQualityService'

const LiveAirQuality: React.FC = () => {
  const [region, setRegion] = useState('all_india')
  const [data, setData] = useState<AirQualityResponse | null>(null)
  const [selected, setSelected] = useState<AirQualityStation | null>(null)
  const [trend, setTrend] = useState<any>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    airQualityService
      .getAirQuality(region)
      .then(setData)
      .finally(() => setLoading(false))
  }, [region])

  const inspectStation = async (st: AirQualityStation) => {
    setSelected(st)
    const sid = st.pm25_sensor_id || st.pm10_sensor_id
    if (!sid) {
      setTrend({ status: 'insufficient_data', measurements: [] })
      return
    }
    const res = await airQualityService.getSensorTrend(sid, 24)
    setTrend(res)
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Live Air Quality Intelligence (OpenAQ v3)</h1>
          <p className="text-xs text-muted mt-1">
            Missing measurements are shown as &quot;Not available&quot; — never defaulted to zero.
          </p>
        </div>
        <select
          value={region}
          onChange={(e) => setRegion(e.target.value)}
          className="bg-card border border-border rounded px-3 py-1.5 text-xs"
        >
          <option value="all_india">All India</option>
          <option value="north">North India</option>
          <option value="west">West India</option>
          <option value="central">Central India</option>
          <option value="east">East India</option>
          <option value="south">South India</option>
        </select>
      </div>

      {loading ? (
        <div className="text-muted py-12 text-center">Querying OpenAQ v3 stations...</div>
      ) : !data || data.stations.length === 0 ? (
        <div className="bg-amber-500/10 border border-amber-500/30 rounded-xl p-6 text-sm text-amber-200">
          Insufficient air-quality monitoring coverage. {data?.error || ''}
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
            <div className="bg-card border border-border rounded-lg p-4">
              <div className="text-muted">Provider Status</div>
              <div className="text-lg font-bold text-cyan mt-1">{data.status}</div>
            </div>
            <div className="bg-card border border-border rounded-lg p-4">
              <div className="text-muted">Stations Reporting</div>
              <div className="text-lg font-bold mt-1">{data.station_count}</div>
            </div>
            <div className="bg-card border border-border rounded-lg p-4">
              <div className="text-muted">ML Model Status</div>
              <div className="text-lg font-bold text-orange mt-1">{data.ml_status}</div>
            </div>
            <div className="bg-card border border-border rounded-lg p-4">
              <div className="text-muted">PM2.5/PM10 Anomalies</div>
              <div className="text-lg font-bold text-alertRed mt-1">{data.anomaly_count}</div>
            </div>
          </div>

          <div className="bg-card border border-border rounded-xl p-5">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-mutedLight mb-3">
              Station PM2.5 / PM10 Comparison
            </h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.stations.slice(0, 15)}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#233149" />
                  <XAxis dataKey="station_name" stroke="#8892B0" fontSize={10} />
                  <YAxis stroke="#8892B0" fontSize={11} />
                  <Tooltip contentStyle={{ backgroundColor: '#0B1220', borderColor: '#233149', fontSize: 12 }} />
                  <Bar dataKey="pm25" name="PM2.5 (µg/m³)" fill="#FF6B35" />
                  <Bar dataKey="pm10" name="PM10 (µg/m³)" fill="#00B4D8" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {selected && (
            <div className="bg-card border border-cyan/50 rounded-xl p-5 space-y-3">
              <div className="flex justify-between items-center">
                <div>
                  <h2 className="font-bold">{selected.station_name}</h2>
                  <p className="text-xs text-muted">
                    ML Anomaly Status: {selected.anomaly_status} {selected.anomaly_explanation ? `— ${selected.anomaly_explanation}` : ''}
                  </p>
                </div>
                <button onClick={() => setSelected(null)} className="text-xs text-muted">
                  Close
                </button>
              </div>
              {trend?.measurements?.length > 1 ? (
                <div className="h-48">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={trend.measurements}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#233149" />
                      <XAxis dataKey="observation_time" hide />
                      <YAxis stroke="#8892B0" fontSize={11} />
                      <Tooltip contentStyle={{ backgroundColor: '#0B1220', borderColor: '#233149', fontSize: 12 }} />
                      <Line type="monotone" dataKey="value" name="Concentration (µg/m³)" stroke="#00B4D8" dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="text-xs text-muted py-4">
                  Insufficient historical measurements returned by OpenAQ for this sensor.
                </div>
              )}
            </div>
          )}

          <div className="bg-card border border-border rounded-xl overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-navy/80 text-muted uppercase border-b border-border">
                <tr>
                  <th className="p-3">Station</th>
                  <th className="p-3">PM2.5</th>
                  <th className="p-3">PM10</th>
                  <th className="p-3">ML Anomaly</th>
                  <th className="p-3">Observation Time</th>
                  <th className="p-3">Trend</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {data.stations.map((s) => (
                  <tr key={s.station_id} className="hover:bg-navy/40">
                    <td className="p-3">
                      <div className="font-semibold">{s.station_name}</div>
                      <div className="text-[11px] text-muted font-mono">
                        {s.latitude.toFixed(4)}, {s.longitude.toFixed(4)}
                      </div>
                    </td>
                    <td className="p-3 font-mono">
                      {s.pm25 != null ? `${s.pm25} ${s.pm25_unit || 'µg/m³'}` : 'Not available'}
                    </td>
                    <td className="p-3 font-mono">
                      {s.pm10 != null ? `${s.pm10} ${s.pm10_unit || 'µg/m³'}` : 'Not available'}
                    </td>
                    <td className="p-3 uppercase font-semibold">{s.anomaly_status}</td>
                    <td className="p-3 font-mono text-[11px]">{new Date(s.observation_time).toLocaleString()}</td>
                    <td className="p-3">
                      <button
                        onClick={() => inspectStation(s)}
                        className="px-2.5 py-1 rounded bg-navy border border-border hover:border-cyan"
                      >
                        Inspect Trend
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  )
}

export default LiveAirQuality
