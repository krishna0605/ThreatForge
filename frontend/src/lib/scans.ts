/** Everything the app asks the backend about scans. */
import { keepPreviousData, queryOptions, useQuery } from '@tanstack/react-query';
import { apiUrl } from './address';
import { ApiError, apiDelete, apiGet, apiPost, apiPut } from './api';
import { ask } from './ask';
import type { CheckState, Verdict } from './scanResult';

export type Severity = 'critical' | 'high' | 'medium' | 'low' | 'info';

export interface ScanRow {
  id: string;
  status: 'queued' | 'running' | 'completed' | 'failed';
  filename: string | null;
  file_size: number | null;
  score: number | null;
  verdict: Verdict | null;
  threats_found: number;
  duration_seconds: number | null;
  created_at: string;
  completed_at: string | null;
  reviewed_at: string | null;
}

export interface Check {
  id: string;
  name: string;
  state: CheckState;
  reason: string;
  can_retry?: boolean;
  ms?: number | null;
  // Every check stores its own kind of result.
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  result?: any;
}

/** Bytes that a rule matched, written as hex digits, and where they are in the file. */
export interface MatchedPlace {
  data: string;
  identifier?: string;
  offset?: number;
}

export interface Finding {
  id: string;
  /** The check that found it. */
  check?: string | null;
  finding_type: string;
  severity: Severity;
  title: string;
  description: string | null;
  remediation: string | null;
  confidence: number | null;
  details: Record<string, unknown>;
  rule_matches?: { rule_name: string; matched_strings: (MatchedPlace | string)[] | null }[];
}

/** One step on the way to the score. The points of all steps add up to it. */
export type ScorePart = { points: number } & (
  | { kind: 'worst'; severity: Severity; title: string | null }
  /** `measured` is false for checks that only know yes or no. */
  | { kind: 'sure'; share: number; measured: boolean }
  | { kind: 'more'; count: number }
  | { kind: 'limit'; limit: number }
  | { kind: 'two_checks' }
);

export interface Evidence {
  enabled?: boolean;
  analyst_explanation?: string | null;
  recommended_action?: string | null;
  mitre_attack?: { technique_id?: string; technique_name?: string; tactic?: string }[];
  top_features?: { feature: string; value?: unknown; impact?: number | null }[];
  limitations?: string[];
}

export interface ScanDetail extends Omit<ScanRow, 'filename' | 'file_size' | 'reviewed_at'> {
  kind: string | null;
  kind_label: string | null;
  complete: boolean | null;
  checks: Check[];
  /** The checks of a running scan. The state is null while a check has not finished. */
  progress?: { id: string; name: string; state: CheckState | null }[];
  findings: Finding[];
  /** Missing for scans that were rated in an earlier way. */
  score_parts?: ScorePart[];
  files: {
    id: string;
    filename: string;
    file_hash_sha256: string | null;
    mime_type: string | null;
    file_size: number | null;
    entropy: number | null;
  }[];
  options?: Record<string, unknown>;
  can_retry?: boolean;
  reviewed_at?: string | null;
  review_note?: string | null;
  research_evidence?: Evidence;
  shared_at?: string;
  expires_at?: string;
}

export interface Pages {
  page: number;
  per_page: number;
  total: number;
  pages: number;
  has_next: boolean;
  has_prev: boolean;
}

export interface ScanFilter {
  q?: string;
  show?: string;
  days?: string;
  sort?: string;
  page?: number;
  per_page?: number;
}

export interface Overview {
  counts: Record<'total' | 'running' | 'failed' | 'to_review' | Verdict, number>;
  activity: { date: string; scans: number; flagged: number }[];
  found: Record<string, number>;
  severity: Record<'critical' | 'high' | 'medium', number>;
}

export interface ShareLink {
  id: string;
  share_url: string;
  created_at: string;
  expires_at: string;
}

export const isRunning = (scan?: { status: string }) => scan?.status === 'queued' || scan?.status === 'running';

const CHECK_AGAIN_MS = 1500;
// Most scans end within a second, so the first few questions follow each other quickly.
const AT_FIRST_MS = 300;
const FIRST_QUESTIONS = 10;

function query(filter: ScanFilter) {
  const values = Object.entries(filter).filter(([, value]) => value !== undefined && value !== '' && value !== 'all');
  return new URLSearchParams(values.map(([key, value]) => [key, String(value)])).toString();
}

export const listScans = (filter: ScanFilter) => apiGet<{ scans: ScanRow[]; pagination: Pages }>(`/scans?${query(filter)}`);

/** What the list of scans shows for the part of its address after the question mark. */
export const filterOf = (params: Pick<URLSearchParams, 'get'>) => ({
  q: params.get('q') ?? '',
  show: params.get('show') ?? 'all',
  days: params.get('days') ?? '',
  sort: params.get('sort') ?? 'newest',
  page: Math.max(1, Number(params.get('page')) || 1),
  per_page: 15,
});

/** A page of scans. Keeps asking while one of them is still running. */
export const scansQuery = (filter: ScanFilter, reports = false) =>
  queryOptions({
    queryKey: ['scans', reports, filter],
    ...ask(`/${reports ? 'reports' : 'scans'}?${query(filter)}`, (answer: { scans?: ScanRow[]; reports?: ScanRow[]; pagination: Pages }) => ({
      scans: answer.scans ?? answer.reports ?? [],
      pagination: answer.pagination,
    })),
    refetchInterval: ({ state }) => (state.data?.scans?.some(isRunning) ? CHECK_AGAIN_MS : false),
  });
export const useScans = (filter: ScanFilter, reports = false) => useQuery({ ...scansQuery(filter, reports), placeholderData: keepPreviousData });

export const getScan = (id: string) => apiGet<ScanDetail>(`/scans/${encodeURIComponent(id)}`);

export const scanQuery = (id: string) =>
  queryOptions({
    queryKey: ['scan', id],
    ...ask<ScanDetail>(`/scans/${encodeURIComponent(id)}`),
    refetchInterval: ({ state }) => (isRunning(state.data) ? (state.dataUpdateCount < FIRST_QUESTIONS ? AT_FIRST_MS : CHECK_AGAIN_MS) : false),
    retry: (count, error) => !(error instanceof ApiError && error.status === 404) && count < 1,
  });
export const useScan = (id: string) => useQuery(scanQuery(id));

export const overviewQuery = () =>
  queryOptions({
    queryKey: ['overview'],
    ...ask<Overview>(`/dashboard/overview?offset=${-new Date().getTimezoneOffset()}`),
    refetchInterval: ({ state }) => (state.data?.counts.running ? 2 * CHECK_AGAIN_MS : false),
  });
export const useOverview = () => useQuery(overviewQuery());

/** Uploads one file and starts its scan. `onProgress` gets a number from 0 to 1. */
export async function uploadScan(file: File, options: Record<string, string>, onProgress: (part: number) => void) {
  // fetch cannot report how much has been sent.
  const send = () =>
    new Promise<XMLHttpRequest>((resolve, reject) => {
      const form = new FormData();
      Object.entries(options).forEach(([key, value]) => form.set(key, value));
      form.set('file', file);
      const request = new XMLHttpRequest();
      request.open('POST', apiUrl('/scans'));
      request.setRequestHeader('Authorization', `Bearer ${localStorage.getItem('access_token')}`);
      request.upload.onprogress = ({ loaded, total }) => onProgress(total ? loaded / total : 0);
      request.onload = () => resolve(request);
      request.onerror = () => reject(new ApiError('The connection was lost.', 0));
      request.send(form);
    });

  let request = await send();
  if (request.status === 401) {
    await apiGet('/auth/me'); // Renews the session, or opens the login page.
    request = await send();
  }
  let answer: { scan_id?: string; error?: string } = {};
  try {
    answer = JSON.parse(request.responseText);
  } catch {
    // A server that is starting can answer with a page.
  }
  if (request.status !== 202 || !answer.scan_id) {
    if (request.status === 413) throw new ApiError('This file is larger than 50 MB.', 413);
    throw new ApiError(answer.error ?? 'The server did not accept the file.', request.status);
  }
  return answer.scan_id;
}

export const retryScan = (id: string) => apiPost(`/scans/${id}/retry`);
export const reviewScan = (id: string, reviewed: boolean, note = '') =>
  apiPut<{ reviewed_at: string | null; review_note: string | null }>(`/scans/${id}/review`, {
    reviewed,
    note: note || null,
  });
export const deleteScans = (ids: string[]) => apiPost<{ deleted: number }>('/reports/batch-delete', { ids });
export const getShareLinks = (id: string) => apiGet<{ links: ShareLink[] }>(`/scans/${id}/share`);
export const createShareLink = (id: string) => apiPost<ShareLink>(`/scans/${id}/share`);
export const removeShareLink = (id: string, link: string) => apiDelete(`/scans/${id}/share/${link}`);
