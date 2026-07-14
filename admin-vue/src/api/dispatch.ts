import {requestJson} from "./http";

export interface MatchActionAdvice {
  key?: string;
  label?: string;
  tone?: string;
  detail?: string;
  priority?: number;
  priority_reason?: string;
}

export interface MatchDispatchAdvice {
  summary?: string;
  strengths?: string[];
  risks?: string[];
  next_steps?: string[];
}

export interface MatchBusinessCompletenessSide {
  completion_percent?: number;
  is_complete?: boolean;
  missing_fields?: string[];
  suggested_reply?: string | null;
}

export interface MatchReplyPrompt {
  target?: "cargo" | "driver";
  label?: string;
  missing_fields?: string[];
  content?: string | null;
}

export interface MatchBusinessCompleteness {
  cargo?: MatchBusinessCompletenessSide;
  vehicle?: MatchBusinessCompletenessSide;
  ready_for_notice?: boolean;
  blocking_reasons?: string[];
  reply_prompts?: MatchReplyPrompt[];
}

export interface MatchSummary {
  text?: string;
  route?: string;
  cargo_route?: string;
  cargo?: string;
  goods?: string;
  cargo_summary?: string;
  driver?: string;
  driver_summary?: string;
  geo_quality_label?: string;
  geo_review_note?: string;
  missing_geo_locations?: string[];
  action?: MatchActionAdvice;
  dispatch_advice?: MatchDispatchAdvice;
  business_completeness?: MatchBusinessCompleteness;
  [key: string]: unknown;
}

export interface MatchRecord {
  id: number;
  cargo_id: number;
  driver_id: number;
  cargo_customer_id: number | null;
  cargo_customer_name: string | null;
  cargo_customer_phone: string | null;
  driver_customer_id: number | null;
  driver_customer_name: string | null;
  driver_customer_phone: string | null;
  cargo_notice_ready: boolean;
  cargo_notice_block_reason: string | null;
  driver_notice_ready: boolean;
  driver_notice_block_reason: string | null;
  notice_status: string | null;
  match_summary: MatchSummary | null;
  score: string | number;
  status: string;
  reason: string | null;
  details: Record<string, unknown> | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface MatchNotice {
  match_id: number;
  match_status: string | null;
  target: "cargo" | "driver";
  status: string;
  customer_id: number | null;
  customer_name: string | null;
  customer_phone: string | null;
  content: string | null;
  block_reason: string | null;
  manual: boolean;
  manual_note: string | null;
  manual_sent_at: string | null;
  last_error: string | null;
  last_failed_at: string | null;
  cargo_route: string;
  cargo_summary: string;
  driver_summary: string;
  updated_at: string | null;
}

export interface MatchRunResult {
  created: number;
  updated: number;
  skipped: number;
}

export interface DraftResult {
  drafted: number;
  failed: number;
  results: Array<{
    match_id: number;
    target: string;
    ok: boolean;
    customer_id: number | null;
    content: string | null;
    error: string | null;
  }>;
}

export interface SendNoticeResult {
  sent: number;
  failed: number;
  results: Array<{
    match_id: number;
    target: string;
    ok: boolean;
    customer_id: number | null;
    message_id: number | null;
    external_msg_id: string | null;
    error: string | null;
    follow_up_id: number | null;
  }>;
}

export interface ManualNoticeResult {
  marked: number;
  failed: number;
  results: Array<{
    match_id: number;
    target: string;
    ok: boolean;
    customer_id: number | null;
    error: string | null;
  }>;
}

export interface FollowUp {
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
}

export interface FollowUpAutoReplySendResult {
  follow_up_id: number;
  customer_id: number;
  sent: boolean;
  message_id: number | null;
  error: Record<string, unknown> | null;
}

export function fetchMatches(params: URLSearchParams) {
  return requestJson<MatchRecord[]>(`/api/admin/matches?${params.toString()}`);
}

export function runMatches() {
  return requestJson<MatchRunResult>("/api/admin/matches/run", {method: "POST"});
}

export function draftMatchNotices(items: Array<{match_id: number; target: "cargo" | "driver"}>) {
  return requestJson<DraftResult>("/api/admin/match-notices/draft", {
    method: "POST",
    body: JSON.stringify({items}),
  });
}

export function sendMatchNotices(items: Array<{match_id: number; target: "cargo" | "driver"}>) {
  return requestJson<SendNoticeResult>("/api/admin/match-notices/send", {
    method: "POST",
    body: JSON.stringify({items}),
  });
}

export function markMatchNoticesManualSent(
  items: Array<{match_id: number; target: "cargo" | "driver"}>,
  note?: string,
) {
  return requestJson<ManualNoticeResult>("/api/admin/match-notices/manual-sent", {
    method: "POST",
    body: JSON.stringify({items, note}),
  });
}

export function fetchMatchNotices(params: URLSearchParams) {
  return requestJson<MatchNotice[]>(`/api/admin/match-notices?${params.toString()}`);
}

export function fetchFollowUps(params: URLSearchParams) {
  return requestJson<FollowUp[]>(`/api/admin/follow-ups?${params.toString()}`);
}

export function updateFollowUp(id: number, payload: Partial<Pick<FollowUp, "status" | "follow_type" | "title" | "content" | "due_at">>) {
  return requestJson<FollowUp>(`/api/admin/follow-ups/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function sendFollowUpAutoReply(id: number) {
  return requestJson<FollowUpAutoReplySendResult>(`/api/admin/follow-ups/${id}/send-auto-reply`, {
    method: "POST",
  });
}
