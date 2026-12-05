import { v1Client } from './fireService'

export interface LiveIncident {
  id: string
  latitude: number
  longitude: number
  cluster_id: number
  detection_count: number
  maximum_frp: number | null
  fire_observation_time: string | null
  nearest_station: any | null
  distance_km: number | null
  pm25: number | null
  pm10: number | null
  anomaly_status: string
  wind_speed_10m: number | null
  wind_direction_10m: number | null
  wind_alignment: string
  priority_score: number
  severity_level: number
  severity_label: string
  factor_breakdown: Record<string, number>
  coverage_note: string
  explanation: string
  freshness: { firms: string; openaq: string; open_meteo: string }
}

export interface LiveAlert {
  id: string
  category: string
  location: string
  data_source: string
  observation_time: string | null
  priority: string
  severity_level: number
  explanation: string
}

export const incidentService = {
  getIncidents: (region = 'all_india', source = 'VIIRS_NOAA20_NRT') =>
    v1Client.get<{ region: string; count: number; incidents: LiveIncident[] }>('/incidents', { params: { region, source } }).then((r) => r.data),
  getAlerts: (region = 'all_india', source = 'VIIRS_NOAA20_NRT') =>
    v1Client.get<{ region: string; count: number; alerts: LiveAlert[] }>('/alerts', { params: { region, source } }).then((r) => r.data),
}
