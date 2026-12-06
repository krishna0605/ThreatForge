import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe as inWords } from '@/components/work/settings/Activity';
import ApiKeys from '@/components/work/settings/ApiKeys';
import Notifications from '@/components/work/settings/Notifications';
import Security from '@/components/work/settings/Security';
import * as api from '@/lib/api';
import { show } from '../show';

jest.mock('@/lib/api', () => ({
  ...jest.requireActual('@/lib/api'),
  apiGet: jest.fn(),
  apiPost: jest.fn(),
  apiPut: jest.fn(),
  apiDelete: jest.fn(),
}));
const apiGet = api.apiGet as jest.Mock;
const apiPost = api.apiPost as jest.Mock;
const apiPut = api.apiPut as jest.Mock;
const apiDelete = api.apiDelete as jest.Mock;

const device = { id: 'd1', browser: 'Chrome', os: 'Windows', ip_address: '10.0.0.1', last_active_at: null, created_at: '2026-12-01T10:00:00Z', is_current: true };
let answers: Record<string, unknown>;

beforeEach(() => {
  [apiGet, apiPost, apiPut, apiDelete].forEach((mock) => mock.mockReset());
  answers = {
    '/auth/me': { data: { id: 'u1', email: 'a@example.com', mfa_enabled: false, recovery_codes_left: 0 } },
    '/security/sessions': { sessions: [device, { ...device, id: 'd2', browser: 'Safari', os: 'iPhone', is_current: false }] },
    '/security/preferences': { session_timeout_enabled: false, session_timeout_minutes: 30, ip_whitelist_enabled: false },
    '/security/allowlist': { enabled: false, entries: [], your_address: '203.0.113.9', covers_you: false },
    '/notifications/preferences': {
      email_threat_alerts: true, email_scan_completions: false, push_critical_alerts: true, push_scan_updates: false,
      email_ready: true, push_key: null, push_on: false,
    },
    '/api-keys': { keys: [], most: 5 },
  };
  apiGet.mockImplementation(async (path: string) => answers[path]);
});

describe('Security', () => {
  it('keeps the form after a wrong password', async () => {
    apiPut.mockRejectedValue(new api.ApiError('The current password is not correct.', 400));
    show(<Security />);
    await userEvent.click(screen.getByText('Change password'));
    await userEvent.type(screen.getByLabelText('Current password'), 'not this one');
    await userEvent.type(screen.getByLabelText('New password'), 'a better one');
    await userEvent.click(screen.getByText('Save password'));
    expect(await screen.findByText('The current password is not correct.')).toBeInTheDocument();
    expect(screen.getByLabelText('New password')).toHaveValue('a better one');
  });

  it('signs out other devices, but not this one', async () => {
    apiDelete.mockResolvedValue({ signed_out: 1 });
    show(<Security />);
    expect(await screen.findByText('This device')).toBeInTheDocument();
    expect(screen.queryByLabelText('Sign out Chrome on Windows')).not.toBeInTheDocument();
    await userEvent.click(screen.getByLabelText('Sign out Safari on iPhone'));
    expect(apiDelete).toHaveBeenCalledWith('/security/sessions/d2');
    await userEvent.click(screen.getByText('Sign out all other devices'));
    expect(apiDelete).toHaveBeenLastCalledWith('/security/sessions');
  });

  it('shows a few devices first, and all of them when asked', async () => {
    answers['/security/sessions'] = { sessions: Array.from({ length: 8 }, (_, i) => ({ ...device, id: `d${i}`, browser: 'unknown browser', os: 'unknown system', is_current: !i })) };
    show(<Security />);
    expect(await screen.findAllByText('Unknown device')).toHaveLength(5);
    await userEvent.click(screen.getByText('Show all 8 devices'));
    expect(screen.getAllByText('Unknown device')).toHaveLength(8);
  });

  it('says why the allowlist stays off, and adds the current address', async () => {
    apiPut.mockRejectedValue(new api.ApiError('Add the address you are using now first.', 400));
    show(<Security />);
    await userEvent.click(await screen.findByLabelText('Only allow the addresses below'));
    expect(await screen.findByText('Add the address you are using now first.')).toBeInTheDocument();
    await userEvent.click(screen.getByText('Add it'));
    expect(apiPost).toHaveBeenCalledWith('/security/allowlist', { network: '203.0.113.9', label: '' });
  });
});

describe('Notifications', () => {
  it('offers only what this server can send', async () => {
    show(<Notifications />);
    const [email, , push] = await screen.findAllByRole('switch');
    expect(email).toBeEnabled();
    expect(push).toBeDisabled();
    expect(screen.getByText('Browser messages are not set up on this server yet.')).toBeInTheDocument();
    apiPut.mockResolvedValue({ ...(answers['/notifications/preferences'] as object), email_threat_alerts: false });
    await userEvent.click(email);
    expect(apiPut).toHaveBeenCalledWith('/notifications/preferences', { email_threat_alerts: false });
    await waitFor(() => expect(email).not.toBeChecked());
  });
});

describe('ApiKeys', () => {
  it('shows a new key once', async () => {
    window.history.replaceState(null, '', '/');
    apiPost.mockResolvedValue({ key: { id: 'k1', label: 'Build', secret: 'tf_secret_value' } });
    show(<ApiKeys />);
    await userEvent.click(await screen.findByText('New key'));
    await userEvent.type(screen.getByLabelText('What is it for?'), 'Build');
    await userEvent.selectOptions(screen.getByLabelText('Works for'), 'No end date');
    await userEvent.click(screen.getByText('Create key'));
    expect(await screen.findByText('tf_secret_value')).toBeInTheDocument();
    expect(apiPost).toHaveBeenCalledWith('/api-keys', { label: 'Build', expires_in_days: null });
    await userEvent.click(screen.getByText('I saved it'));
    expect(screen.queryByText('tf_secret_value')).not.toBeInTheDocument();
  });
});

describe('Activity', () => {
  it.each([
    ['login', {}, 'Signed in'],
    ['sessions_ended', { signed_out: 2 }, 'Signed out 2 other devices'],
    ['api_key_created', { label: 'Build' }, 'API key created: Build'],
    ['something_new', {}, 'Something new'],
  ])('says %s in words', (action, details, words) => expect(inWords({ action, details })).toBe(words));
});
