import { v1Client } from './fireService'
import { LiveAlert, LiveIncident } from './incidentService'

export interface ProviderStatusInfo {
  status: string
  last_fetched_at: string | null
  latest_observation_at: string | null
  ml_status?: string
  attribution?: string
  attribution_url?: string
  error: string | null
}

export interface DashboardSummaryResponse {
  region: string
  refreshed_at: string
  kpis: {
    active_fire_detections: number
    detected_fire_clusters: number
    available_aq_stations: number
    pm25_anomaly_count: number
    investigation_priority_incidents: number
  }
  providers: {
    nasa_firms: ProviderStatusInfo
    openaq: ProviderStatusInfo
    weather_api: ProviderStatusInfo
  }
  incidents: LiveIncident[]
  alerts: LiveAlert[]
}

export const dashboardService = {
  getRegions: () => v1Client.get('/regions').then((r) => r.data),
  getSummary: (region = 'all_india', source = 'VIIRS_NOAA20_NRT') =>
    v1Client.get<DashboardSummaryResponse>('/dashboard/summary', { params: { region, source } }).then((r) => r.data),
  getDataStatus: (region = 'all_india') =>
    v1Client.get('/data-status', { params: { region } }).then((r) => r.data),
}
