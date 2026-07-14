import {requestJson} from "./http";

export interface Message {
  id: number;
  customer_id: number | null;
  customer_name: string | null;
  customer_phone: string | null;
  customer_avatar_url: string | null;
  source: string;
  external_msg_id: string | null;
  sender_type: string;
  msg_type: string;
  content: string | null;
  processed_content: string | null;
  media_id: string | null;
  raw_payload: Record<string, unknown> | null;
  classification: string | null;
  parsed_result: Record<string, unknown> | null;
  business_records: Record<string, unknown>[];
  parsing_meta: Record<string, unknown> | null;
  training_label: string | null;
  training_note: string | null;
  training_labeled_at: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface MessageList {
  items: Message[];
  total: number;
  limit: number;
  offset: number;
  has_more: boolean;
}

export interface MessageTrainingStatus {
  labeled_total: number;
  business_total: number;
  other_total: number;
  auto_review_total: number;
  unlabeled_customer_messages: number;
  min_recommended_samples: number;
  ready_for_training: boolean;
  model_exists: boolean;
  fasttext_model_exists: boolean;
  report_exists: boolean;
  updated_at: string | null;
}

export interface ReprocessResult {
  processed: number;
  business_updates: number;
  ready_follow_ups: number;
}

export interface BusinessSession {
  id: number;
  customer_id: number;
  session_type: string;
  status: string;
  state: Record<string, unknown>;
  last_message_id: number | null;
  customer_name: string | null;
  customer_phone: string | null;
  last_message_content: string | null;
  completion_percent: number;
  missing_fields: string[];
  suggested_reply: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface SessionReplyDraft {
  session_id: number;
  customer_id: number;
  content: string;
  missing_fields: string[];
}

export interface SessionBatchCommitResult {
  committed: number;
  failed: number;
  results: Array<{
    session_id: number;
    ok: boolean;
    entity_type: string | null;
    entity_id: number | null;
    created: boolean | null;
    error: string | null;
  }>;
}

export function fetchMessages(params: URLSearchParams) {
  return requestJson<MessageList>(`/api/admin/messages?${params.toString()}`);
}

export function fetchAttachmentMessages(params: URLSearchParams) {
  return requestJson<MessageList>(`/api/admin/messages/attachments?${params.toString()}`);
}

export function sendCustomerReply(customerId: number, content: string) {
  return requestJson<Message>(`/api/admin/customers/${customerId}/reply`, {
    method: "POST",
    body: JSON.stringify({content, match_id: null, notice_target: null}),
  });
}

export function updateProcessedContent(id: number, processedContent: string) {
  return requestJson<Message>(`/api/admin/messages/${id}/processed-content`, {
    method: "PATCH",
    body: JSON.stringify({processed_content: processedContent, reprocess: true}),
  });
}

export function transcribeAttachment(id: number) {
  return requestJson<Message>(`/api/admin/messages/${id}/transcribe`, {
    method: "POST",
  });
}

export function fetchMessageTrainingStatus() {
  return requestJson<MessageTrainingStatus>("/api/admin/messages/training/status");
}

export function updateMessageTrainingLabel(id: number, label: "business" | "other" | null) {
  return requestJson<Message>(`/api/admin/messages/${id}/training-label`, {
    method: "PATCH",
    body: JSON.stringify({label, reprocess: label === "business"}),
  });
}

export function reprocessMessage(id: number) {
  return requestJson<ReprocessResult>(`/api/admin/messages/${id}/reprocess`, {
    method: "POST",
  });
}

export function reprocessMessages(params: URLSearchParams) {
  return requestJson<ReprocessResult>(`/api/admin/messages/reprocess?${params.toString()}`, {
    method: "POST",
  });
}

export function fetchSessions(params: URLSearchParams) {
  return requestJson<BusinessSession[]>(`/api/admin/sessions?${params.toString()}`);
}

export function fetchSessionReplyDraft(id: number) {
  return requestJson<SessionReplyDraft>(`/api/admin/sessions/${id}/reply-draft`);
}

export function commitSession(id: number) {
  return requestJson<SessionBatchCommitResult["results"][number] & {match_created?: number; match_updated?: number}>(
    `/api/admin/sessions/${id}/commit`,
    {method: "POST"},
  );
}

export function commitSessions(sessionIds: number[]) {
  return requestJson<SessionBatchCommitResult>("/api/admin/sessions/commit-batch", {
    method: "POST",
    body: JSON.stringify({session_ids: sessionIds}),
  });
}
