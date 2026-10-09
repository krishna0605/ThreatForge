'use client';

const API_BASE = process.env.NEXT_PUBLIC_API_URL || '/api/proxy';

// Refresh token concurrency control
let isRefreshing = false;
let failedQueue: Array<{
  resolve: (value: unknown) => void;
  reject: (reason?: unknown) => void;
}> = [];

// The proxy adds /api itself. A direct backend address needs it here.
export const apiUrl = (path: string) => (API_BASE.startsWith('/') ? `${API_BASE}${path}` : `${API_BASE}/api${path}`);

// Helper to construct headers
function getHeaders(token: string | null = null, isMultipart = false): HeadersInit {
  const headers: HeadersInit = {};
  if (!isMultipart) {
    headers['Content-Type'] = 'application/json';
  }
  
  const accessToken = token || (typeof window !== 'undefined' ? localStorage.getItem('access_token') : null);
  if (accessToken) {
    headers['Authorization'] = `Bearer ${accessToken}`;
  }
  return headers;
}

// Process queued requests
const processQueue = (error: Error | null, token: string | null = null) => {
  failedQueue.forEach(prom => {
    if (error) {
      prom.reject(error);
    } else {
      prom.resolve(token);
    }
  });
  failedQueue = [];
};

async function handleResponse(res: Response) {
  if (res.status === 401) {
    if (typeof window !== 'undefined') {
      localStorage.removeItem('access_token');
      localStorage.removeItem('refresh_token');
      localStorage.removeItem('user');
      const { pathname, search } = window.location;
      window.location.href = `/login?next=${encodeURIComponent(pathname + search)}`;
    }
  }
  if (!res.ok) {
    const data = await res.json().catch(() => ({ error: 'Request failed' }));
    // Include validation details if available for better debugging
    const errorMsg = data.error || data.message || `HTTP ${res.status}`;
    const details = data.details ? ` (${data.details.join(', ')})` : '';
    throw new ApiError(errorMsg + details, res.status);
  }
  return res.json();
}

// Internal request handler with refresh logic
async function request(path: string, options: RequestInit = {}) {
  // When using the proxy (/api/proxy), the proxy route already adds /api/ prefix.
  // When using a direct backend URL, we need to add /api ourselves.
  const isProxy = API_BASE.startsWith('/');
  const url = isProxy ? `${API_BASE}${path}` : `${API_BASE}/api${path}`;
  
  // Default headers if not provided
  if (!options.headers) {
      const isFormData = options.body instanceof FormData;
      options.headers = getHeaders(null, isFormData);
  }

  const res = await fetch(url, options);

  // Intercept 401
  if (res.status === 401) {
    // If this was already a refresh attempt (path is refresh), let handleResponse handle it (logout)
    if (path === '/auth/refresh') {
       return handleResponse(res);
    }

    if (isRefreshing) {
      return new Promise((resolve, reject) => {
        failedQueue.push({ resolve, reject });
      }).then(token => {
        // Retry with new token
        const newHeaders = new Headers(options.headers);
        newHeaders.set('Authorization', `Bearer ${token}`);
        return fetch(url, { ...options, headers: newHeaders });
      }).then(handleResponse);
    }
    
    // Start refresh
    const refreshToken = typeof window !== 'undefined' ? localStorage.getItem('refresh_token') : null;
    
    if (!refreshToken) {
         // No refresh token, proceed to standard 401 handling (logout)
         return handleResponse(res);
    }
    
    isRefreshing = true;
    
    try {
        const refreshHeaders = {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${refreshToken}`
        };
        
        const refreshUrl = isProxy ? `${API_BASE}/auth/refresh` : `${API_BASE}/api/auth/refresh`;
        const refreshRes = await fetch(refreshUrl, {
            method: 'POST',
            headers: refreshHeaders
        });
        
        const refreshData = await refreshRes.json();
        
        if (refreshRes.ok && refreshData.status === 'success') {
            const newAccessToken = refreshData.data.access_token;
            localStorage.setItem('access_token', newAccessToken);
            
            processQueue(null, newAccessToken);
            isRefreshing = false;
            
            // Retry original request
            const newHeaders = new Headers(options.headers);
            newHeaders.set('Authorization', `Bearer ${newAccessToken}`);
            const retryRes = await fetch(url, { ...options, headers: newHeaders });
            return handleResponse(retryRes);
        } else {
            throw new Error('Refresh failed');
        }
    } catch (error) {
        processQueue(error as Error, null);
        isRefreshing = false;
        return handleResponse(res); 
    }
  }

  return handleResponse(res);
}

export async function apiGet<T = unknown>(path: string): Promise<T> {
  return request(path, { method: 'GET' });
}

export async function apiPost<T = unknown>(path: string, body?: unknown): Promise<T> {
  return request(path, { 
    method: 'POST', 
    body: JSON.stringify(body) 
  });
}

export async function apiPut<T = unknown>(path: string, body: unknown): Promise<T> {
  return request(path, { 
    method: 'PUT', 
    body: JSON.stringify(body) 
  });
}

export async function apiDelete<T = unknown>(path: string): Promise<T> {
  return request(path, { method: 'DELETE' });
}

export async function apiUpload(path: string, formData: FormData) {
  return request(path, {
    method: 'POST',
    body: formData
  });
}

export async function getDashboardSummary() {
  return await apiGet('/dashboard/summary');
}

export async function getDashboardStats() {
  return await apiGet('/dashboard/stats');
}

export async function getDashboardActivity() {
  return await apiGet('/dashboard/activity');
}

export async function getThreatDistribution() {
  return await apiGet('/dashboard/threat-distribution');
}

export async function getScans(page = 1, per_page = 10, status = '', order = 'desc') {
  let query = `/scans?page=${page}&per_page=${per_page}&order=${order}`;
  if (status) query += `&status=${status}`;
  return await apiGet(query);
}

export async function getScan(scanId: string, mode: 'summary' | 'detail' = 'detail') {
  const query = mode === 'summary' ? '?mode=summary' : '';
  return await apiGet(`/scans/${scanId}${query}`);
}

export async function getReports(page = 1, per_page = 5, search = '', threat = 'all', date = 'all') {
  const params = new URLSearchParams({
    page: String(page),
    per_page: String(per_page),
    search,
    threat,
    date,
  });
  return await apiGet(`/reports?${params}`);
}

export async function getReport(reportId: string) {
  return await apiGet(`/reports/${reportId}`);
}

export async function deleteReports(ids: string[]) {
  return await apiPost('/reports/batch-delete', { ids });
}

export async function getRules(category = '', severity = '') {
  const params = new URLSearchParams({ mode: 'summary' });
  if (category) params.set('category', category);
  if (severity) params.set('severity', severity);
  return await apiGet(`/rules?${params}`);
}

export async function getRule(ruleId: string) {
  return await apiGet(`/rules/${ruleId}`);
}

export async function getSecurityHealth() {
  return await apiGet('/dashboard/security-health');
}

export async function getSeverityBreakdown() {
  return await apiGet('/dashboard/severity-breakdown');
}

export async function getSecurityActions() {
  return await apiGet('/dashboard/security-actions');
}

export async function getThreatMapData() {
  return await apiGet('/threats/map');
}

export async function getThreatOrigins() {
  return await apiGet('/threats/origins');
}

type ResearchFilters = Record<string, string | number | undefined>;

function researchQuery(params: ResearchFilters = {}) {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== '') {
      query.set(key, String(value));
    }
  });
  const value = query.toString();
  return value ? `?${value}` : '';
}

export interface ResearchArtifactStatus {
  datasets_documented?: boolean;
  experiments_indexed?: boolean;
  results_available?: boolean;
  explanations_available?: boolean;
  error_analysis_available?: boolean;
}

export interface ResearchOverview {
  title: string;
  primary_task: string;
  summary: string;
  research_questions: string[];
  counts: {
    datasets: number;
    experiments: number;
    models: number;
    sample_outputs: number;
  };
  latest_experiment: ResearchExperiment | null;
  artifact_status: ResearchArtifactStatus;
}

export interface ResearchDataset {
  dataset_id: string;
  name: string;
  priority: string;
  task: string;
  status: string;
  source_url?: string;
  raw_path?: string;
  processed_path?: string;
  contains_malware_binaries: boolean;
  safe_to_handle_on_dev_machine: boolean;
  card_path?: string;
  notes?: string;
}

export interface ResearchExperiment {
  id: string;
  experiment_id: string;
  run_id: string;
  task: string;
  dataset_id: string;
  model_stage?: string;
  seed?: number;
  status: string;
  config_path?: string;
  run_dir?: string;
  metrics_path?: string;
  analysis_path?: string;
  explanations_path?: string;
  metrics_summary?: Record<string, number | string | null>;
  artifact_paths?: Record<string, unknown>;
  dataset_summary?: Record<string, unknown>;
  limitations?: string[];
  created_at?: string;
  indexed_at?: string;
  artifact_availability?: {
    metrics: boolean;
    analysis: boolean;
    explanations: boolean;
  };
  models?: ResearchModel[];
}

export interface ResearchModel {
  id?: string;
  model_name: string;
  model_version?: string;
  task?: string;
  dataset_id?: string;
  model_family?: string;
  model_stage?: string;
  model_type?: string;
  metrics_summary?: Record<string, number | string | null>;
}

export interface ResearchMetricRow {
  experiment_id?: string;
  run_id?: string;
  model_name: string;
  accuracy?: number | null;
  precision?: number | null;
  recall?: number | null;
  f1?: number | null;
  roc_auc?: number | null;
  pr_auc?: number | null;
  false_positive_rate?: number | null;
  false_negative_rate?: number | null;
  latency_ms_per_sample?: number | null;
}

export interface ResearchTopFeature {
  feature: string;
  value?: string | number | boolean | null;
  impact?: number | null;
  direction?: string;
  method?: string;
}

export interface ResearchExplanation {
  sample_id: string;
  model?: string;
  dataset_id?: string;
  prediction?: number | null;
  prediction_label?: string | null;
  confidence?: number | null;
  risk_score?: number | null;
  top_features: ResearchTopFeature[];
  rule_matches: Record<string, unknown>[];
  analyst_explanation?: string;
  recommended_action?: string;
  limitations: string[];
}

export interface ResearchErrorRow {
  sample_id: string;
  model_name?: string;
  dataset_id?: string;
  prediction?: number | null;
  prediction_label?: string | null;
  true_label?: number | null;
  confidence?: number | null;
  risk_score?: number | null;
  error_type?: string | null;
  top_features?: ResearchTopFeature[];
}

export async function getResearchOverview() {
  return apiGet<ResearchOverview>('/research/overview');
}

export async function getResearchDatasets(filters: { task?: string; priority?: string; status?: string } = {}) {
  return apiGet<{ datasets: ResearchDataset[] }>(`/research/datasets${researchQuery(filters)}`);
}

export async function getResearchExperiments(filters: {
  page?: number;
  per_page?: number;
  dataset_id?: string;
  task?: string;
  model?: string;
  stage?: string;
  status?: string;
} = {}) {
  return apiGet<{
    experiments: ResearchExperiment[];
    pagination: { page: number; per_page: number; total: number; pages: number };
  }>(`/research/experiments${researchQuery(filters)}`);
}

export async function getResearchExperiment(idOrRunId: string) {
  return apiGet<ResearchExperiment>(`/research/experiments/${encodeURIComponent(idOrRunId)}`);
}

export async function getResearchResults(filters: {
  dataset_id?: string;
  task?: string;
  model?: string;
  stage?: string;
} = {}) {
  return apiGet<{
    filters: Record<string, string>;
    metrics: ResearchMetricRow[];
    limitations: string[];
  }>(`/research/results${researchQuery(filters)}`);
}

export async function getResearchExplainability(sampleId: string, filters: { run_id?: string; experiment_id?: string; model?: string } = {}) {
  return apiGet<ResearchExplanation>(`/research/explainability/${encodeURIComponent(sampleId)}${researchQuery(filters)}`);
}

export async function getResearchErrorAnalysis(filters: {
  run_id?: string;
  experiment_id?: string;
  model?: string;
  error_type?: string;
  limit?: number;
} = {}) {
  return apiGet<{
    summary: {
      false_positive_count: number;
      false_negative_count: number;
      high_confidence_error_count: number;
      case_study_count: number;
    };
    errors: ResearchErrorRow[];
    threshold_tradeoffs: Record<string, unknown>[];
    limitations: string[];
  }>(`/research/error-analysis${researchQuery(filters)}`);
}

// ─── Security Settings ─────────────────────────────────
export async function changePassword(current_password: string, new_password: string, confirm_password: string) {
  return apiPut('/auth/change-password', { current_password, new_password, confirm_password });
}

export async function enrollMFA() {
  return apiPost('/auth/mfa/enroll');
}

export async function verifyMFA(totp_code: string) {
  return apiPost('/auth/mfa/verify', { totp_code });
}

export async function disableMFA(totp_code: string) {
  return apiPost('/auth/mfa/disable', { totp_code });
}

export async function getSecuritySessions() {
  return apiGet('/security/sessions');
}

export async function revokeSession(sessionId: string) {
  return apiDelete(`/security/sessions/${sessionId}`);
}

export async function getSecurityPreferences() {
  return apiGet('/security/preferences');
}

export async function updateSecurityPreferences(prefs: Record<string, unknown>) {
  return apiPut('/security/preferences', prefs);
}

export async function getIpWhitelist() {
  return apiGet('/security/ip-whitelist');
}

export async function addIpWhitelist(cidr_range: string, label: string) {
  return apiPost('/security/ip-whitelist', { cidr_range, label });
}

export async function removeIpWhitelist(entryId: string) {
  return apiDelete(`/security/ip-whitelist/${entryId}`);
}

export async function getAuditLogs(page = 1, per_page = 20) {
  return apiGet(`/security/audit-logs?page=${page}&per_page=${per_page}`);
}

// ─── Notification Settings ─────────────────────────
export async function getNotificationPrefs() {
  return apiGet('/notifications/preferences');
}

export async function updateNotificationPrefs(prefs: Record<string, unknown>) {
  return apiPut('/notifications/preferences', prefs);
}

export async function subscribePush(subscription: PushSubscriptionJSON) {
  return apiPost('/notifications/push/subscribe', { subscription });
}

export async function unsubscribePush() {
  return apiPost('/notifications/push/unsubscribe', {});
}

export async function getNotifications(page = 1, per_page = 20) {
  return apiGet(`/notifications?page=${page}&per_page=${per_page}`);
}

export async function markNotificationRead(id: string) {
  return apiPut(`/notifications/${id}/read`, {});
}

export async function markAllRead() {
  return apiPut('/notifications/read-all', {});
}

export async function getUnreadCount() {
  return apiGet('/notifications/unread-count');
}

export async function sendTestNotification(channel = 'all') {
  return apiPost('/notifications/test', { channel });
}
