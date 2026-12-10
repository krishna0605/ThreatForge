import { readPerson, signOut } from '@/lib/person';
import { confirmCode, finishGoogle, leaveLoginNote, logIn, pageAfterLogin, prepare, saveNewPassword, takeLoginNote } from '@/lib/session';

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
    expect(await finishGoogle('?error=access_denied')).toEqual({ status: 'error', message: expect.stringContaining('You cancelled') });
    expect(await finishGoogle('?error=server_error')).toEqual({ status: 'error', message: expect.stringContaining('did not finish') });
    getSession.mockResolvedValue({ data: { session: null } });
    expect((await finishGoogle('')).status).toBe('error');
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

describe('messages', () => {
  const refuse = (status: number, body: unknown) => fetchMock.mockResolvedValueOnce({ ok: false, status, json: async () => body });

  it.each([
    [429, { error: 'Too many requests', message: '5 per 1 minute' }, /Wait a minute/],
    [429, { error: 'Too many requests', message: '20 per 1 hour' }, /Wait an hour/],
    [401, { message: 'Invalid email or password' }, /do not match/],
    [403, { message: 'This network is not allowed.' }, /not allowed/],
    [503, { message: 'Sign-in is not available' }, /did not answer/],
  ])('explains a %s at the password', async (status, body, message) => {
    refuse(status, body);
    expect(await logIn('a@example.com', 'x')).toEqual({ status: 'error', message: expect.stringMatching(message) });
  });

  it('tells a wrong code from a sign-in that took too long', async () => {
    sessionStorage.setItem('mfa_temp_token', 'short');
    refuse(401, { message: 'Invalid code' });
    expect(await confirmCode('1')).toEqual({ status: 'error', message: expect.stringContaining('not right') });
    refuse(401, { msg: 'Token has expired' });
    expect(await confirmCode('1')).toEqual({ status: 'error', message: expect.stringContaining('too long') });
  });

  it('sends a new password to our own server', async () => {
    fetchMock.mockResolvedValueOnce({ ok: true, status: 200, json: async () => ({ message: 'Password saved' }) });
    expect(await saveNewPassword('link', 'a longer one')).toEqual({ status: 'done', message: 'Password saved' });
    expect(fetchMock.mock.calls[0][0]).toContain('/auth/reset-password');
  });

  it('shows a note for the login page once', () => {
    leaveLoginNote('Hello');
    expect([takeLoginNote(), takeLoginNote()]).toEqual(['Hello', '']);
  });
});

describe('prepare', () => {
  it('fetches the files a page names, each once', async () => {
    fetchMock.mockResolvedValue({ text: async () => '<script src="/_next/static/a.js"></script><link href="/_next/static/b.css"/>"/_next/static/a.js"' });
    await prepare('/scans');
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual(['/scans', '/_next/static/a.js', '/_next/static/b.css']);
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
