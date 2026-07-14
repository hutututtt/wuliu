import {requestJson} from "./http";

export interface DictionaryPayload {
  name: string;
  label: string;
  count: number;
  words: string[];
}

export type DictionaryMap = Record<string, DictionaryPayload>;

export function fetchDictionaries() {
  return requestJson<DictionaryMap>("/api/admin/dictionaries");
}

export function updateDictionary(name: string, words: string[]) {
  return requestJson<DictionaryPayload>(`/api/admin/dictionaries/${encodeURIComponent(name)}`, {
    method: "PUT",
    body: JSON.stringify({words}),
  });
}

export interface ParserDebugResult {
  classification?: string;
  confidence?: number;
  fields?: Record<string, unknown>;
  reasons?: string[];
  [key: string]: unknown;
}

export function debugMessageParser(payload: {text: string; customer_id: number | null}) {
  return requestJson<ParserDebugResult>("/api/admin/message-parser/debug", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
