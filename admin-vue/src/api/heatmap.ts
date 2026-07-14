import { requestJson } from './http'

export interface Cargo {
  id: number
  goods_name: string
  from_city: string
  from_address: string
  to_city: string
  to_address: string
  weight_ton: number | null
  truck_type: string | null
  status: string
}

export interface Vehicle {
  id: number
  driver_id: number
  driver_name: string
  plate_number: string
  truck_type: string
  capacity_ton: number | null
  current_city: string
  target_city: string
}

export interface MatchRecord {
  match_id: number
  vehicle_id: number
  driver_id: number
  customer_id: number
  driver_name: string
  phone: string
  plate_number: string
  truck_type: string
  score: number
  status: string
  reason: string
}

export interface HeatmapFeature {
  type: string
  id: string
  properties: Record<string, any>
  geometry: {
    type: string
    coordinates: [number, number]
  }
}

export interface HeatmapData {
  type: string
  features: HeatmapFeature[]
  statistics: {
    pending_cargo_count: number
    available_vehicle_count: number
    active_match_count: number
  }
  cargos?: Cargo[]
  vehicles?: Vehicle[]
}

export async function fetchHeatmapData(city?: string): Promise<HeatmapData> {
  const params = city ? `?city=${encodeURIComponent(city)}` : ''
  return requestJson<HeatmapData>(`/api/admin/heatmap/data${params}`)
}

export async function fetchCargoMatches(cargoId: number): Promise<{
  cargo_id: number
  cargo: Cargo
  matches: MatchRecord[]
}> {
  return requestJson(`/api/admin/heatmap/cargo/${cargoId}/matches`)
}

export async function confirmMatch(cargoId: number, vehicleId: number): Promise<{
  status: string
  cargo_id: number
  vehicle_id: number
  match_id: number
  closed_count: number
}> {
  return requestJson(`/api/admin/heatmap/cargo/${cargoId}/confirm-match?vehicle_id=${vehicleId}`, {
    method: 'POST',
  })
}

export async function rejectAllMatches(cargoId: number): Promise<{
  status: string
  cargo_id: number
  closed_count: number
}> {
  return requestJson(`/api/admin/heatmap/cargo/${cargoId}/reject-all`, {
    method: 'POST',
  })
}

export async function getHeatmapStatistics(): Promise<{
  pending_cargo_count: number
  available_vehicle_count: number
  recommended_match_count: number
  confirmed_match_count: number
  timestamp: string
}> {
  return requestJson('/api/admin/heatmap/statistics')
}
