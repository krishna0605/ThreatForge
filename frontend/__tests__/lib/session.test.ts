import { finishGoogle, pageAfterLogin, readPerson, signOut } from '@/lib/session';

const getSession = jest.fn();
const exchangeCodeForSession = jest.fn();
const supabaseSignOut = jest.fn();
jest.mock('@/lib/supabase', () => ({
  supabase: {
    auth: {
      getSession: () => getSession(),
      exchangeCodeForSession: (code: string) => exchangeCodeForSession(code),
      signOut: () => supabaseSignOut(),
    },
  },
}));

const user = { id: 'u1', email: 'a@example.com', display_name: 'A' };
const fetchMock = jest.fn();
const answer = (status: number, data: unknown) =>
  fetchMock.mockResolvedValueOnce({ ok: status < 400, status, json: async () => ({ data }) });

beforeEach(() => {
  jest.clearAllMocks();
  fetchMock.mockReset();
  global.fetch = fetchMock as unknown as typeof fetch;
  localStorage.clear();
  sessionStorage.clear();
});

describe('pageAfterLogin', () => {
  it('returns to the page that asked for the login', () => {
    expect(pageAfterLogin('?next=%2Fscans%3Fshow%3Dto_review')).toBe('/scans?show=to_review');
    expect(pageAfterLogin('')).toBe('/dashboard');
  });

  it.each(['https://example.org/scans', '//example.org', '/\\example.org', 'javascript:alert(1)', 'http://['])(
    'never leaves the app for %s',
    (next) => expect(pageAfterLogin(`?next=${encodeURIComponent(next)}`)).toBe('/dashboard'),
  );
});

describe('finishGoogle', () => {
  it('signs in with the session the library has made from the address', async () => {
    getSession.mockResolvedValue({ data: { session: { access_token: 'google' } } });
    answer(200, { access_token: 'mine', refresh_token: 'again', user });
    expect(await finishGoogle('?code=abc')).toEqual({ status: 'signed-in' });
    expect(exchangeCodeForSession).not.toHaveBeenCalled();
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ access_token: 'google' });
    expect(readPerson()).toEqual(user);
  });

  it('exchanges the code itself when there is no session yet', async () => {
    getSession.mockResolvedValue({ data: { session: null } });
    exchangeCodeForSession.mockResolvedValue({ data: { session: { access_token: 'google' } } });
    answer(200, { mfa_required: true, temp_token: 'short' });
    expect(await finishGoogle('?code=abc')).toEqual({ status: 'code-needed' });
    expect(sessionStorage.getItem('mfa_temp_token')).toBe('short');
  });

  it('stops when the person said no, or nothing came back', async () => {
    expect((await finishGoogle('?error=access_denied')).status).toBe('error');
    getSession.mockResolvedValue({ data: { session: null } });
    expect((await finishGoogle('')).status).toBe('error');
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

describe('signOut', () => {
  it('forgets the person even when the server does not answer', async () => {
    localStorage.setItem('access_token', 'mine');
    localStorage.setItem('user', JSON.stringify(user));
    expect(readPerson()).toEqual(user);
    fetchMock.mockRejectedValue(new Error('offline'));
    await signOut();
    expect(readPerson()).toBeNull();
    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBe('Bearer mine');
  });
});
