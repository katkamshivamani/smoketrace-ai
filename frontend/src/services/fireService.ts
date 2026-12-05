import axios from 'axios'

export const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api'
export const v1Client = axios.create({ baseURL: `${API_BASE}/v1`, timeout: 45000 })

export interface FireDetection {
  id: string
  source: string
  satellite: string | null
  instrument: string | null
  latitude: number
  longitude: number
  frp: number | null
  confidence: string
  daynight: string | null
  observation_time: string
  cluster_id?: number | null
}

export interface FireCluster {
  cluster_id: number
  detection_count: number
  centroid_latitude: number
  centroid_longitude: number
  average_frp: number | null
  maximum_frp: number | null
  first_observation_time: string | null
  last_observation_time: string | null
}

export interface FiresResponse {
  provider: string
  region: string
  bbox: number[]
  source: string
  status: string
  error: string | null
  last_fetched_at: string
  latest_observation_at: string | null
  total_detections: number
  total_clusters: number
  detections: FireDetection[]
  clusters: FireCluster[]
}

export const fireService = {
  getFires: (region = 'all_india', source = 'VIIRS_NOAA20_NRT', days = 2) =>
    v1Client.get<FiresResponse>('/fires', { params: { region, source, days } }).then((r) => r.data),
  getHotspots: (region = 'all_india', source = 'VIIRS_NOAA20_NRT') =>
    v1Client.get('/hotspots', { params: { region, source } }).then((r) => r.data),
}
