import React, { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { FiresResponse, fireService } from '../services/fireService'

const LiveFires: React.FC = () => {
  const [region, setRegion] = useState('all_india')
  const [source, setSource] = useState('VIIRS_NOAA20_NRT')
  const [data, setData] = useState<FiresResponse | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    fireService
      .getFires(region, source, 2)
      .then(setData)
      .finally(() => setLoading(false))
  }, [region, source])

  const frpChart = (data?.detections || [])
    .filter((d) => d.frp != null)
    .slice(0, 25)
    .map((d, idx) => ({ idx: `#${idx + 1}`, frp: d.frp }))

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Live Fire Intelligence (NASA FIRMS)</h1>
          <p className="text-xs text-muted mt-1">
            Near-real-time thermal detections and DBSCAN hotspot clusters. FIRMS does not identify burned material type.
          </p>
        </div>
        <div className="flex gap-2 text-xs">
          <select value={region} onChange={(e) => setRegion(e.target.value)} className="bg-card border border-border rounded px-3 py-1.5">
            <option value="all_india">All India</option>
            <option value="north">North India</option>
            <option value="west">West India</option>
            <option value="central">Central India</option>
            <option value="east">East India</option>
            <option value="south">South India</option>
          </select>
          <select value={source} onChange={(e) => setSource(e.target.value)} className="bg-card border border-border rounded px-3 py-1.5">
            <option value="VIIRS_NOAA20_NRT">VIIRS NOAA-20 NRT</option>
            <option value="VIIRS_NOAA21_NRT">VIIRS NOAA-21 NRT</option>
            <option value="VIIRS_SNPP_NRT">VIIRS SNPP NRT</option>
            <option value="MODIS_NRT">MODIS NRT</option>
          </select>
        </div>
      </div>

      {loading ? (
        <div className="text-muted py-12 text-center">Fetching NASA FIRMS satellite detections...</div>
      ) : data ? (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
            <div className="bg-card border border-border rounded-lg p-4">
              <div className="text-muted">Provider Status</div>
              <div className="text-lg font-bold text-fire mt-1">{data.status}</div>
            </div>
            <div className="bg-card border border-border rounded-lg p-4">
              <div className="text-muted">Individual Detections</div>
              <div className="text-lg font-bold mt-1">{data.total_detections}</div>
            </div>
            <div className="bg-card border border-border rounded-lg p-4">
              <div className="text-muted">DBSCAN Clusters</div>
              <div className="text-lg font-bold text-orange mt-1">{data.total_clusters}</div>
            </div>
            <div className="bg-card border border-border rounded-lg p-4">
              <div className="text-muted">Latest Observation</div>
              <div className="text-xs font-mono mt-1">
                {data.latest_observation_at ? new Date(data.latest_observation_at).toLocaleString() : 'None'}
              </div>
            </div>
          </div>

          {frpChart.length > 0 && (
            <div className="bg-card border border-border rounded-xl p-5">
              <h2 className="text-sm font-semibold uppercase tracking-wider text-mutedLight mb-3">
                Fire Radiative Power (FRP MW) Sample
              </h2>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={frpChart}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#233149" />
                    <XAxis dataKey="idx" stroke="#8892B0" fontSize={10} />
                    <YAxis stroke="#8892B0" fontSize={11} />
                    <Tooltip contentStyle={{ backgroundColor: '#0B1220', borderColor: '#233149', fontSize: 12 }} />
                    <Bar dataKey="frp" name="FRP (MW)" fill="#FF6B35" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          <div className="bg-card border border-border rounded-xl overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-navy/80 text-muted uppercase border-b border-border">
                <tr>
                  <th className="p-3">Coordinates</th>
                  <th className="p-3">Satellite / Source</th>
                  <th className="p-3">FRP (MW)</th>
                  <th className="p-3">Confidence</th>
                  <th className="p-3">DBSCAN Cluster</th>
                  <th className="p-3">Observation Time</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {data.detections.slice(0, 60).map((d) => (
                  <tr key={d.id} className="hover:bg-navy/40">
                    <td className="p-3 font-mono">
                      {d.latitude.toFixed(4)}, {d.longitude.toFixed(4)}
                    </td>
                    <td className="p-3">{d.satellite || d.source}</td>
                    <td className="p-3 font-mono">{d.frp != null ? d.frp.toFixed(1) : 'Not reported'}</td>
                    <td className="p-3 uppercase">{d.confidence}</td>
                    <td className="p-3 font-mono">{d.cluster_id != null && d.cluster_id !== -1 ? `Cluster #${d.cluster_id}` : 'Unclustered'}</td>
                    <td className="p-3 font-mono text-[11px]">{new Date(d.observation_time).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : null}
    </div>
  )
}

export default LiveFires
