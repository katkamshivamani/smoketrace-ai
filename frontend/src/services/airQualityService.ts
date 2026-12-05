import { v1Client } from './fireService'

export interface AirQualityStation {
  station_id: string
  station_name: string
  latitude: number
  longitude: number
  pm25: number | null
  pm25_unit: string | null
  pm25_sensor_id: number | null
  pm10: number | null
  pm10_unit: string | null
  pm10_sensor_id: number | null
  observation_time: string
  freshness: string
  anomaly_status: 'anomalous' | 'normal' | 'insufficient_data'
  anomaly_score: number | null
  anomaly_explanation: string | null
}

export interface AirQualityResponse {
  provider: string
  region: string
  status: string
  error: string | null
  last_fetched_at: string
  latest_observation_at: string | null
  station_count: number
  anomaly_count: number
  ml_status: string
  stations: AirQualityStation[]
  anomalies: any[]
}

export const airQualityService = {
  getAirQuality: (region = 'all_india') =>
    v1Client.get<AirQualityResponse>('/air-quality', { params: { region } }).then((r) => r.data),
  getSensorTrend: (sensorId: number, limit = 24) =>
    v1Client.get(`/air-quality/sensors/${sensorId}/trend`, { params: { limit } }).then((r) => r.data),
}
