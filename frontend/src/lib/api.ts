/** Sends requests to the backend as the person who is signed in. */

import { takeEarly } from './early';

const API_BASE = process.env.NEXT_PUBLIC_API_URL || '/api/proxy';

// The proxy adds /api itself. A direct backend address needs it here.
export const apiUrl = (path: string) => (API_BASE.startsWith('/') ? `${API_BASE}${path}` : `${API_BASE}/api${path}`);

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

function send(path: string, { method, body }: { method: string; body?: BodyInit }, token: string | null) {
  // The browser writes the type of a form itself, with the boundary between its parts.
  const headers: Record<string, string> = body instanceof FormData ? {} : { 'Content-Type': 'application/json' };
  if (token) headers.Authorization = `Bearer ${token}`;
  return fetch(apiUrl(path), { method, headers, body });
}

function goToLogin() {
  ['access_token', 'refresh_token', 'user'].forEach((key) => localStorage.removeItem(key));
  const { pathname, search } = window.location;
  window.location.replace(`/login?next=${encodeURIComponent(pathname + search)}`);
}

/** A new access token, or null when the sign-in is over. */
async function renew() {
  const token = localStorage.getItem('refresh_token');
  if (!token) return null;
  const response = await send('/auth/refresh', { method: 'POST' }, token);
  // A server that is starting or busy says nothing about the sign-in.
  if (response.status === 429 || response.status >= 500) throw new ApiError('The server did not answer.', response.status);
  const renewed: string | undefined = response.ok ? (await response.json()).data?.access_token : undefined;
  if (renewed) localStorage.setItem('access_token', renewed);
  return renewed ?? null;
}

let renewing: Promise<string | null> | null = null;
/** Requests that find out at the same time share one renewal. */
function renewOnce() {
  renewing ??= renew().finally(() => {
    renewing = null;
  });
  return renewing;
}

async function request<T>(path: string, options: { method: string; body?: BodyInit }): Promise<T> {
  let response = await ((options.method === 'GET' && takeEarly(path)) || send(path, options, localStorage.getItem('access_token')));
  if (response.status === 401) {
    const token = await renewOnce();
    if (token) response = await send(path, options, token);
    if (!token || response.status === 401) goToLogin();
  }
  if (!response.ok) {
    const answer = await response.json().catch(() => ({}));
    const details = Array.isArray(answer.details) ? ` (${answer.details.join(', ')})` : '';
    throw new ApiError((answer.error || answer.message || `HTTP ${response.status}`) + details, response.status);
  }
  return response.json();
}

export const apiGet = <T = unknown>(path: string) => request<T>(path, { method: 'GET' });
export const apiPost = <T = unknown>(path: string, body?: unknown) => request<T>(path, { method: 'POST', body: JSON.stringify(body) });
export const apiPut = <T = unknown>(path: string, body: unknown) => request<T>(path, { method: 'PUT', body: JSON.stringify(body) });
export const apiDelete = <T = unknown>(path: string) => request<T>(path, { method: 'DELETE' });
export const apiUpload = <T = unknown>(path: string, form: FormData) => request<T>(path, { method: 'POST', body: form });
