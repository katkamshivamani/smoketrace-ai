import { v1Client } from './fireService'

export interface WeatherRecord {
  location_name?: string | null
  region_name?: string | null
  latitude: number
  longitude: number
  temperature_2m: number | null
  relative_humidity_2m: number | null
  wind_speed_10m: number | null
  wind_direction_10m: number | null
  wind_dir_compass?: string | null
  wind_gusts_kph?: number | null
  wind_toward_deg: number | null
  precipitation: number | null
  cloud_cover: number | null
  condition_text?: string | null
  forecast?: {
    date: string | null
    maxtemp_c: number | null
    mintemp_c: number | null
    daily_chance_of_rain: number | null
    condition_text: string | null
  } | null
  observation_time: string
  source: string
}

export interface WeatherResponse {
  provider: string
  attribution: string
  attribution_url: string
  region: string
  status: string
  error: string | null
  last_fetched_at: string
  latest_observation_at: string | null
  records: WeatherRecord[]
}

export const weatherService = {
  getWeather: (region = 'all_india') =>
    v1Client.get<WeatherResponse>('/weather', { params: { region } }).then((r) => r.data),
}
