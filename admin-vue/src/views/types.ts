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
