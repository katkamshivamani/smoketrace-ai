import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { v1Client } from '../services/fireService'

const FALLBACK_FEATURES = [
  {
    name: 'Live Environmental Dashboard',
    route: '/',
    function:
      'Aggregates real-time KPIs (active fires, DBSCAN clusters, OpenAQ stations, PM2.5 anomalies, priority incidents) with automatic polling and provider freshness badges.',
  },
  {
    name: 'Interactive Intelligence Map',
    route: '/map',
    function:
      'Renders CARTO Dark Matter / Voyager / OSM India basemaps with individual NASA FIRMS detections, DBSCAN cluster circles, OpenAQ stations, and priority incidents.',
  },
  {
    name: 'Fire Intelligence (NASA FIRMS + DBSCAN)',
    route: '/fires',
    function:
      'Fetches VIIRS/MODIS satellite thermal detections using a 2-day UTC window (to cover overpass gaps), displays FRP distribution, and clusters nearby fires via Haversine DBSCAN.',
  },
  {
    name: 'Air Quality & Isolation Forest',
    route: '/air-quality',
    function:
      'Queries OpenAQ v3 stations for PM2.5/PM10, never substitutes zeroes for missing values, fetches 24h sensor trends, and flags statistical anomalies via Isolation Forest.',
  },
  {
    name: 'Geospatial Priority & Alerts',
    route: '/alerts',
    function:
      'Pairs fire clusters with nearest AQ stations to compute 0–100 investigation priority scores without claiming causation.',
  },
  {
    name: 'System Diagnostics & 3h Logs',
    route: '/system',
    function:
      'Verifies .env API keys, probes provider latency/overpass lag, summarizes past 3-hour intervals, and exports downloadable CSV/JSON pipeline logs.',
  },
]

const AboutPage: React.FC = () => {
  const [features, setFeatures] = useState<any[]>(FALLBACK_FEATURES)

  useEffect(() => {
    v1Client
      .get('/diagnostics')
      .then((res) => {
        if (res.data?.features?.length) {
          setFeatures(res.data.features)
        }
      })
      .catch(() => {})
  }, [])

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">About SmokeTrace AI</h1>
        <p className="text-xs text-slate-400 mt-1">
          Platform architecture, feature guide, machine learning methodology, and responsible interpretation.
        </p>
      </div>

      {/* Shifted Platform Features & Functions Guide */}
      <section className="space-y-3">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
          Platform Features &amp; Functions Guide
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {features.map((f: any) => (
            <Link
              key={f.route}
              to={f.route}
              className="bg-slate-900/80 border border-slate-800 hover:border-cyan-500/50 rounded-xl p-4 space-y-1.5 transition-colors"
            >
              <div className="flex items-center justify-between">
                <span className="font-bold text-sm text-white">{f.name}</span>
                <span className="text-[11px] font-mono text-cyan-400">{f.route}</span>
              </div>
              <p className="text-xs text-slate-400 leading-relaxed">{f.function}</p>
            </Link>
          ))}
        </div>
      </section>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="bg-slate-900/80 border border-slate-800 rounded-xl p-5 space-y-3 text-sm text-slate-300">
          <h2 className="text-base font-bold text-white">Algorithms &amp; Severity Scoring</h2>
          <ul className="list-disc pl-5 space-y-1.5 text-xs">
            <li>
              <strong>DBSCAN Hotspot Clustering:</strong> Groups thermal detections using spherical Haversine distance.
            </li>
            <li>
              <strong>Isolation Forest Anomaly Detection:</strong> Flags statistical PM2.5/PM10 deviations with explicit
              insufficient-data fallbacks.
            </li>
            <li>
              <strong>Explainable Priority Scoring (0–100):</strong> Weighted combination of Air Quality Intensity (30),
              Fire Hotspot Density (20), Residential Proximity (20), Wind Alignment (15), and Persistence/Trend (15).
            </li>
            <li>
              <strong>4-Level Severity Scale:</strong> Level 1 Normal, Level 2 Elevated, Level 3 High, Level 4 Critical.
            </li>
          </ul>
        </section>

        <section className="bg-slate-900/80 border border-slate-800 rounded-xl p-5 space-y-3 text-sm text-slate-300">
          <h2 className="text-base font-bold text-white">Responsible Interpretation</h2>
          <p className="text-xs text-slate-400 leading-relaxed">
            Fire detections, air-quality anomalies, and wind alignment represent spatial and temporal evidence for
            investigation prioritization only. Correlation never proves causation, and NASA FIRMS does not identify the
            type of material being burned. Missing measurements are never defaulted to zero.
          </p>
        </section>
      </div>
    </div>
  )
}

export default AboutPage
