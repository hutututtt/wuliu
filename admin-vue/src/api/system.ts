import {requestJson} from "./http";

export interface DashboardRead {
  totals: {
    customers: number;
    messages: number;
    cargo: number;
    drivers: number;
    matches: number;
    follow_ups: number;
    pending_replies: number;
    ready_sessions: number;
    collecting_sessions: number;
  };
  last_24h: {
    customers: number;
    messages: number;
  };
  status: {
    cargo: Record<string, number>;
    drivers: Record<string, number>;
    matches: Record<string, number>;
    follow_ups: Record<string, number>;
    follow_up_types: Record<string, number>;
  };
  business: {
    confirmed_matches: number;
    completed_matches: number;
    completed_cargo: number;
    on_trip_drivers: number;
    available_drivers: number;
  };
  notice_queue: Record<string, Record<string, number>>;
  analytics: {
    match_conversion_rate: number;
    match_conversion_label: string;
    repeat_customers: number;
    repeat_customer_rate: number;
    driver_response_rate: number;
    driver_response_label: string;
    notice_send_rate: number;
    notice_send_label: string;
    hot_routes: Array<{route: string; count: number}>;
    customer_type_counts: Array<{type: string; count: number}>;
  };
  match_geo_quality: Record<string, number>;
  match_action_summary: Array<{
    key: string;
    label: string;
    tone: string;
    detail: string;
    count: number;
  }>;
  session_missing_fields: Array<{field: string; count: number}>;
  matching_strategy_snapshot: {
    need_geo: boolean;
    selected_provider: string;
    free_quota_summary: string;
    amap_configured: boolean;
    distance_mode: string;
    min_recommend_score: number;
  };
  follow_ups: Array<{
    id: number;
    customer_id: number;
    status: string;
    follow_type: string;
    title: string;
    content: string | null;
    due_at: string | null;
    completed_at: string | null;
    customer_name: string | null;
    customer_phone: string | null;
    created_at: string | null;
    updated_at: string | null;
  }>;
  recent: {
    message_at: string | null;
    customer_at: string | null;
    wecom_sync_at: string | null;
    wecom_sync_status: string | null;
    wecom_sync_error: string | null;
  };
}

export interface RuntimeHealthItem {
  key: string;
  title: string;
  status: string;
  tone: string;
  summary: string;
  detail: string | null;
  next_step: string | null;
  command: string | null;
  checked_at: string;
  latency_ms: number | null;
}

export interface RuntimeHealth {
  generated_at: string;
  status: string;
  ready_count: number;
  warning_count: number;
  down_count: number;
  items: RuntimeHealthItem[];
}

export interface AlertItem {
  key: string;
  title: string;
  severity: string;
  tone: string;
  source: string;
  summary: string;
  detail: string | null;
  next_step: string | null;
  command: string | null;
  count: number;
  created_at: string;
}

export interface AlertsRead {
  generated_at: string;
  status: string;
  critical_count: number;
  warning_count: number;
  info_count: number;
  items: AlertItem[];
}

export interface ProjectHealthItem {
  key: string;
  title: string;
  status: string;
  tone: string;
  summary: string;
  next_step: string | null;
  priority: number;
}

export interface ProjectHealth {
  generated_at: string;
  completion_score: number;
  ready_count: number;
  warning_count: number;
  missing_count: number;
  items: ProjectHealthItem[];
  next_actions: ProjectHealthItem[];
}

export interface OperationLog {
  id: number;
  actor: string;
  action: string;
  entity_type: string;
  entity_id: number | null;
  summary: string;
  changes: Record<string, unknown> | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface GeoStatus {
  amap_configured: boolean;
  provider: string;
  selected_provider: string;
  free_quota_summary: string;
  offline_points: number;
  cached_points: number;
  cached_routes: number;
  distance_mode: string;
  locations_seen: number;
  resolved_locations: number;
  unresolved_locations: string[];
}

export interface DispatchMapPoint {
  id: string;
  role: string;
  entity_type: string;
  entity_id: number;
  customer_id: number | null;
  customer_name: string | null;
  customer_phone: string | null;
  title: string;
  subtitle: string | null;
  location: string;
  longitude: number;
  latitude: number;
  source: string;
  status: string | null;
  updated_at: string | null;
  meta: Record<string, unknown>;
}

export interface DispatchMapLine {
  id: string;
  match_id: number;
  kind: string;
  from_point_id: string;
  to_point_id: string;
  coordinates: Array<{lng: number; lat: number}>;
  title: string;
  subtitle: string | null;
  status: string;
  score: number;
  action_key: string | null;
  action_label: string | null;
  tone: string;
  updated_at: string | null;
}

export interface DispatchMapRead {
  amap_js_key_configured: boolean;
  amap_js_key: string | null;
  amap_security_js_code_configured: boolean;
  amap_security_js_code: string | null;
  mode: string;
  generated_at: string;
  points: DispatchMapPoint[];
  lines: DispatchMapLine[];
  stats: Record<string, number>;
  warnings: string[];
}

export function fetchDashboard() {
  return requestJson<DashboardRead>("/api/admin/dashboard");
}

export function fetchGeoStatus() {
  return requestJson<GeoStatus>("/api/admin/geo/status");
}

export function fetchRuntimeHealth() {
  return requestJson<RuntimeHealth>("/api/admin/runtime-health");
}

export function fetchAlerts() {
  return requestJson<AlertsRead>("/api/admin/alerts");
}

export function fetchProjectHealth() {
  return requestJson<ProjectHealth>("/api/admin/project-health");
}

export function fetchOperationLogs(params: URLSearchParams) {
  return requestJson<OperationLog[]>(`/api/admin/operation-logs?${params.toString()}`);
}

export function fetchDispatchMap(mode: string) {
  return requestJson<DispatchMapRead>(`/api/admin/dispatch-map?${new URLSearchParams({mode}).toString()}`);
}
