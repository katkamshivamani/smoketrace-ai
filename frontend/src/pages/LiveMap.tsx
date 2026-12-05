import React, { useCallback, useEffect, useState } from 'react'
import { Circle, CircleMarker, MapContainer, Popup, TileLayer } from 'react-leaflet'
import { airQualityService } from '../services/airQualityService'
import { fireService } from '../services/fireService'
import { incidentService } from '../services/incidentService'

const CARTO_KEY = import.meta.env.VITE_CARTO_API_KEY || 'cb1_5li0_1_55d5cbec7d6fbf7ff7f4c84b'

const LiveMap: React.FC = () => {
  const [region, setRegion] = useState('all_india')
  const [source, setSource] = useState('VIIRS_NOAA20_NRT')
  const [basemap, setBasemap] = useState<'dark' | 'voyager' | 'osm'>('dark')
  const [fires, setFires] = useState<any[]>([])
  const [clusters, setClusters] = useState<any[]>([])
  const [stations, setStations] = useState<any[]>([])
  const [incidents, setIncidents] = useState<any[]>([])
  const [layers, setLayers] = useState({ detections: true, clusters: true, stations: true, incidents: true })
  const [loading, setLoading] = useState(true)

  const loadMap = useCallback(async () => {
    setLoading(true)
    try {
      const [fRes, aqRes, incRes] = await Promise.all([
        fireService.getFires(region, source, 2),
        airQualityService.getAirQuality(region),
        incidentService.getIncidents(region, source),
      ])
      setFires(fRes.detections || [])
      setClusters(fRes.clusters || [])
      setStations(aqRes.stations || [])
      setIncidents(incRes.incidents || [])
    } finally {
      setLoading(false)
    }
  }, [region, source])

  useEffect(() => {
    loadMap()
  }, [loadMap])

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Live Environmental Intelligence Map</h1>
          <p className="text-xs text-muted">
            NASA FIRMS satellite detections ({fires.length}), DBSCAN clusters ({clusters.length}), OpenAQ stations (
            {stations.length}), and priority incidents ({incidents.length}).
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <select
            value={region}
            onChange={(e) => setRegion(e.target.value)}
            className="bg-card border border-border rounded px-2.5 py-1.5"
          >
            <option value="all_india">All India</option>
            <option value="north">North India</option>
            <option value="west">West India</option>
            <option value="central">Central India</option>
            <option value="east">East India</option>
            <option value="south">South India</option>
          </select>

          <select
            value={source}
            onChange={(e) => setSource(e.target.value)}
            className="bg-card border border-border rounded px-2.5 py-1.5"
          >
            <option value="VIIRS_NOAA20_NRT">VIIRS NOAA-20</option>
            <option value="VIIRS_NOAA21_NRT">VIIRS NOAA-21</option>
            <option value="VIIRS_SNPP_NRT">VIIRS SNPP</option>
            <option value="MODIS_NRT">MODIS</option>
          </select>

          <select
            value={basemap}
            onChange={(e) => setBasemap(e.target.value as 'dark' | 'voyager' | 'osm')}
            className="bg-card border border-border rounded px-2.5 py-1.5"
          >
            <option value="dark">CARTO Dark Matter</option>
            <option value="voyager">CARTO Voyager</option>
            <option value="osm">OpenStreetMap</option>
          </select>

          {Object.entries(layers).map(([k, v]) => (
            <button
              key={k}
              onClick={() => setLayers((prev) => ({ ...prev, [k]: !v }))}
              className={`px-2.5 py-1 rounded border capitalize ${
                v ? 'bg-cyan/20 border-cyan/50 text-cyan' : 'bg-card border-border text-muted'
              }`}
            >
              {k}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
        <div className="lg:col-span-3 bg-card border border-border rounded-xl overflow-hidden h-[580px] relative">
          {loading && (
            <div className="absolute top-3 right-3 z-[1000] bg-navy/90 border border-border px-3 py-1 rounded text-xs text-cyan">
              Fetching live feeds...
            </div>
          )}
          <MapContainer center={[22.5, 79.0]} zoom={5} minZoom={4} maxZoom={17} style={{ height: '100%', width: '100%' }}>
            {basemap === 'dark' && (
              <TileLayer
                url={`https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png?key=${CARTO_KEY}`}
                attribution="&copy; OpenStreetMap contributors &copy; CARTO"
              />
            )}
            {basemap === 'voyager' && (
              <TileLayer
                url={`https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png?key=${CARTO_KEY}`}
                attribution="&copy; OpenStreetMap contributors &copy; CARTO"
              />
            )}
            {basemap === 'osm' && (
              <TileLayer
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                attribution="&copy; OpenStreetMap contributors"
              />
            )}

            {/* Individual NASA FIRMS Detections */}
            {layers.detections &&
              fires.map((f) => (
                <CircleMarker
                  key={f.id}
                  center={[f.latitude, f.longitude]}
                  radius={4}
                  pathOptions={{ color: '#FF6B35', fillColor: '#FF6B35', fillOpacity: 0.75, weight: 1 }}
                >
                  <Popup>
                    <div className="text-xs text-slate-900 space-y-1">
                      <div className="font-bold">NASA FIRMS Detection</div>
                      <div>Satellite: {f.satellite || f.source}</div>
                      <div>FRP: {f.frp != null ? `${f.frp} MW` : 'Not reported'}</div>
                      <div>Confidence: {f.confidence}</div>
                      <div>Observed: {new Date(f.observation_time).toLocaleString()}</div>
                    </div>
                  </Popup>
                </CircleMarker>
              ))}

            {/* DBSCAN Fire Clusters */}
            {layers.clusters &&
              clusters.map((cl) => (
                <Circle
                  key={`cl-${cl.cluster_id}`}
                  center={[cl.centroid_latitude, cl.centroid_longitude]}
                  radius={Math.max(8000, cl.detection_count * 2500)}
                  pathOptions={{ color: '#F59E0B', fillColor: '#F59E0B', fillOpacity: 0.18, weight: 2 }}
                >
                  <Popup>
                    <div className="text-xs text-slate-900 space-y-1">
                      <div className="font-bold">DBSCAN Fire Cluster #{cl.cluster_id}</div>
                      <div>Detections: {cl.detection_count}</div>
                      <div>Max FRP: {cl.maximum_frp != null ? `${cl.maximum_frp} MW` : 'N/A'}</div>
                    </div>
                  </Popup>
                </Circle>
              ))}

            {/* OpenAQ Monitoring Stations */}
            {layers.stations &&
              stations.map((s) => (
                <CircleMarker
                  key={s.station_id}
                  center={[s.latitude, s.longitude]}
                  radius={6}
                  pathOptions={{
                    color: s.anomaly_status === 'anomalous' ? '#EF4444' : '#00B4D8',
                    fillColor: s.anomaly_status === 'anomalous' ? '#EF4444' : '#00B4D8',
                    fillOpacity: 0.9,
                    weight: 2,
                  }}
                >
                  <Popup>
                    <div className="text-xs text-slate-900 space-y-1">
                      <div className="font-bold">{s.station_name}</div>
                      <div>PM2.5: {s.pm25 != null ? `${s.pm25} ${s.pm25_unit || 'µg/m³'}` : 'Not available'}</div>
                      <div>PM10: {s.pm10 != null ? `${s.pm10} ${s.pm10_unit || 'µg/m³'}` : 'Not available'}</div>
                      <div>ML Status: {s.anomaly_status}</div>
                      <div>Observed: {new Date(s.observation_time).toLocaleString()}</div>
                    </div>
                  </Popup>
                </CircleMarker>
              ))}

            {/* Investigation Priority Incidents */}
            {layers.incidents &&
              incidents.map((inc) => (
                <CircleMarker
                  key={inc.id}
                  center={[inc.latitude, inc.longitude]}
                  radius={9}
                  pathOptions={{ color: '#E74C3C', fillColor: '#DC2626', fillOpacity: 0.55, weight: 2.5 }}
                >
                  <Popup>
                    <div className="text-xs text-slate-900 space-y-1">
                      <div className="font-bold">{inc.id} (L{inc.severity_level} {inc.severity_label})</div>
                      <div>Priority: {inc.priority_score.toFixed(1)}/100</div>
                      <div>{inc.explanation}</div>
                    </div>
                  </Popup>
                </CircleMarker>
              ))}
          </MapContainer>
        </div>

        <div className="bg-card border border-border rounded-xl p-4 space-y-3 text-xs">
          <h2 className="font-semibold uppercase tracking-wider text-mutedLight">Live Map Legend</h2>
          <div className="flex items-center gap-2">
            <span className="w-3 h-3 rounded-full bg-fire inline-block" /> Individual FIRMS Detection
          </div>
          <div className="flex items-center gap-2">
            <span className="w-3 h-3 rounded-full bg-amber-500/60 border border-amber-400 inline-block" /> DBSCAN Fire Cluster
          </div>
          <div className="flex items-center gap-2">
            <span className="w-3 h-3 rounded-full bg-cyan inline-block" /> OpenAQ Station (Normal)
          </div>
          <div className="flex items-center gap-2">
            <span className="w-3 h-3 rounded-full bg-red-500 inline-block" /> OpenAQ Station (ML Anomaly)
          </div>
          <div className="flex items-center gap-2">
            <span className="w-3 h-3 rounded-full bg-red-600 border-2 border-red-300 inline-block" /> Priority Incident
          </div>
          <div className="pt-3 border-t border-border text-[11px] text-muted">
            Fire detections and AQ anomalies represent spatial/temporal evidence for investigation, not proof of causation.
          </div>
        </div>
      </div>
    </div>
  )
}

export default LiveMap
