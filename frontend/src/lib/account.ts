/** Everything the settings pages ask the backend. */
import { useQuery } from '@tanstack/react-query';
import { apiDelete, apiGet, apiPost, apiPut } from './api';
import { ask } from './ask';
import type { Person } from './person';

export interface Me extends Person {
  mfa_enabled: boolean;
  recovery_codes_left: number;
  created_at: string;
}

export interface Device {
  id: string;
  browser: string | null;
  os: string | null;
  ip_address: string | null;
  last_active_at: string | null;
  created_at: string;
  is_current: boolean;
}

export interface SecurityChoices {
  session_timeout_enabled: boolean;
  session_timeout_minutes: number;
  ip_whitelist_enabled: boolean;
  google_second_step: boolean;
}

export interface Allowlist {
  enabled: boolean;
  entries: { id: string; cidr_range: string; label: string | null; created_at: string }[];
  your_address: string | null;
  covers_you: boolean;
}

export interface ActivityEntry {
  id: string;
  action: string;
  resource_type: string | null;
  resource_id: string | null;
  details: Record<string, unknown>;
  ip_address: string | null;
  created_at: string;
}

export interface MessageChoices {
  email_threat_alerts: boolean;
  email_scan_completions: boolean;
  push_critical_alerts: boolean;
  push_scan_updates: boolean;
}

export interface MessageSettings extends MessageChoices {
  /** Whether this server can send emails at all, and the key for browser messages if it has one. */
  email_ready: boolean;
  push_key: string | null;
  push_on: boolean;
}

export interface ApiKey {
  id: string;
  label: string;
  key_prefix: string;
  created_at: string;
  last_used_at: string | null;
  expires_at: string | null;
}

type Wrapped<T> = { data: T };

export const useMe = () => useQuery({ queryKey: ['me'], ...ask('/auth/me', ({ data }: Wrapped<Me>) => data) });
export const saveName = (display_name: string) => apiPut<Wrapped<Me>>('/auth/me', { display_name }).then(({ data }) => data);
export const changePassword = (current_password: string, new_password: string) =>
  apiPut<{ signed_out: number }>('/auth/change-password', { current_password, new_password });

export interface SecondStep {
  secret: string;
  qr_uri: string;
  recovery_codes: string[];
}
export const startSecondStep = () => apiPost<Wrapped<SecondStep>>('/auth/mfa/enroll').then(({ data }) => data);
export const confirmSecondStep = (totp_code: string) => apiPost('/auth/mfa/verify', { totp_code });
export const stopSecondStep = (totp_code: string) => apiPost('/auth/mfa/disable', { totp_code });

export const useDevices = () =>
  useQuery({ queryKey: ['devices'], queryFn: () => apiGet<{ sessions: Device[] }>('/security/sessions').then(({ sessions }) => sessions.toSorted((a, b) => Number(b.is_current) - Number(a.is_current))) });
export const endDevice = (id: string) => apiDelete(`/security/sessions/${id}`);
export const endOtherDevices = () => apiDelete<{ signed_out: number }>('/security/sessions');

const FIVE_MINUTES = 5 * 60_000;
export const useSecurityChoices = () =>
  useQuery({ queryKey: ['security-choices'], queryFn: () => apiGet<SecurityChoices>('/security/preferences'), staleTime: FIVE_MINUTES });
export const saveSecurityChoices = (changes: Partial<SecurityChoices>) => apiPut<SecurityChoices>('/security/preferences', changes);

export const useAllowlist = () => useQuery({ queryKey: ['allowlist'], queryFn: () => apiGet<Allowlist>('/security/allowlist') });
export const allowNetwork = (network: string, label: string) => apiPost('/security/allowlist', { network, label });
export const removeNetwork = (id: string) => apiDelete(`/security/allowlist/${id}`);

export const getActivity = (before: string | null) =>
  apiGet<{ entries: ActivityEntry[]; next: string | null }>(`/security/activity${before ? `?${new URLSearchParams({ before })}` : ''}`);

export const useMessageSettings = () =>
  useQuery({ queryKey: ['message-settings'], queryFn: () => apiGet<MessageSettings>('/notifications/preferences') });
export const saveMessageChoices = (changes: Partial<MessageChoices>) => apiPut<MessageSettings>('/notifications/preferences', changes);
export const addBrowser = (subscription: PushSubscriptionJSON) => apiPut<MessageSettings>('/notifications/push', { subscription });
export const removeBrowser = () => apiDelete<MessageSettings>('/notifications/push');
export const sendTestMessage = () => apiPost<{ sent: { email: boolean; push: boolean } }>('/notifications/test', {});

export const useApiKeys = () => useQuery({ queryKey: ['api-keys'], queryFn: () => apiGet<{ keys: ApiKey[]; most: number }>('/api-keys') });
export const createApiKey = (label: string, expires_in_days: number | null) =>
  apiPost<{ key: ApiKey & { secret: string } }>('/api-keys', { label, expires_in_days }).then(({ key }) => key);
export const deleteApiKey = (id: string) => apiDelete(`/api-keys/${id}`);
