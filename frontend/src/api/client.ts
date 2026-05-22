/**
 * Thin fetch wrapper. Phase 2 will inject the LIFF ID token automatically.
 */

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? '/api';

export interface ApiClientOptions extends RequestInit {
  apiKey?: string;
}

export async function apiFetch(path: string, opts: ApiClientOptions = {}): Promise<Response> {
  const { apiKey, headers, ...rest } = opts;
  const merged: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((headers as Record<string, string>) ?? {}),
  };
  if (apiKey) merged['X-API-Key'] = apiKey;
  return fetch(`${API_BASE}${path}`, { ...rest, headers: merged });
}

export async function getJSON<T>(path: string, opts?: ApiClientOptions): Promise<T> {
  const r = await apiFetch(path, { method: 'GET', ...opts });
  if (!r.ok) throw new Error(`GET ${path} failed: ${r.status}`);
  return (await r.json()) as T;
}
