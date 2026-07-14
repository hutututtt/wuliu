import {requestJson} from "./http";

export interface Customer {
  id: number;
  customer_type: string;
  name: string | null;
  phone: string | null;
  wecom_external_userid: string | null;
  wecom_open_kfid: string | null;
  source_channel: string | null;
  credit_level: string | null;
  tags: string[] | null;
  remark: string | null;
  latest_message_at: string | null;
  latest_message_content: string | null;
  latest_message_sender_type: string | null;
  needs_reply: boolean;
  created_at: string | null;
  updated_at: string | null;
}

export interface Cargo {
  id: number;
  customer_id: number | null;
  customer_name: string | null;
  customer_phone: string | null;
  status: string;
  from_city: string | null;
  from_address: string | null;
  to_city: string | null;
  to_address: string | null;
  goods_name: string | null;
  weight_ton: string | number | null;
  volume_cbm: string | number | null;
  truck_type_required: string | null;
  truck_length_required: string | null;
  load_time: string | null;
  remark: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface Driver {
  id: number;
  customer_id: number | null;
  customer_name: string | null;
  customer_phone: string | null;
  status: string;
  driver_name: string | null;
  phone: string | null;
  plate_number: string | null;
  truck_type: string | null;
  truck_length: string | null;
  capacity_ton: string | number | null;
  current_city: string | null;
  current_address: string | null;
  target_city: string | null;
  target_address: string | null;
  available_time: string | null;
  remark: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export type CustomerPayload = Partial<
  Pick<
    Customer,
    | "customer_type"
    | "name"
    | "phone"
    | "wecom_external_userid"
    | "wecom_open_kfid"
    | "source_channel"
    | "credit_level"
    | "tags"
    | "remark"
  >
>;

export type CargoPayload = Partial<
  Pick<
    Cargo,
    | "customer_id"
    | "status"
    | "from_city"
    | "from_address"
    | "to_city"
    | "to_address"
    | "goods_name"
    | "weight_ton"
    | "volume_cbm"
    | "truck_type_required"
    | "truck_length_required"
    | "load_time"
    | "remark"
  >
>;

export type DriverPayload = Partial<
  Pick<
    Driver,
    | "customer_id"
    | "status"
    | "driver_name"
    | "phone"
    | "plate_number"
    | "truck_type"
    | "truck_length"
    | "capacity_ton"
    | "current_city"
    | "current_address"
    | "target_city"
    | "target_address"
    | "available_time"
    | "remark"
  >
>;

export function fetchCustomers(params: URLSearchParams) {
  return requestJson<Customer[]>(`/api/admin/customers?${params.toString()}`);
}

export function createCustomer(payload: CustomerPayload) {
  return requestJson<Customer>("/api/admin/customers", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateCustomer(id: number, payload: CustomerPayload) {
  return requestJson<Customer>(`/api/admin/customers/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function fetchCargo(params: URLSearchParams) {
  return requestJson<Cargo[]>(`/api/admin/cargo?${params.toString()}`);
}

export function createCargo(payload: CargoPayload) {
  return requestJson<Cargo>("/api/admin/cargo", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateCargo(id: number, payload: CargoPayload) {
  return requestJson<Cargo>(`/api/admin/cargo/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function fetchDrivers(params: URLSearchParams) {
  return requestJson<Driver[]>(`/api/admin/drivers?${params.toString()}`);
}

export function createDriver(payload: DriverPayload) {
  return requestJson<Driver>("/api/admin/drivers", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateDriver(id: number, payload: DriverPayload) {
  return requestJson<Driver>(`/api/admin/drivers/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}
