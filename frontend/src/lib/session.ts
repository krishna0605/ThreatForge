/**
 * Sign-in calls for the public pages.
 *
 * These pages load without the dashboard's code, so this file stays small and
 * talks to the API directly. It stores the same values the dashboard reads.
 */

const API = process.env.NEXT_PUBLIC_API_URL || '/api/proxy';
const endpoint = (path: string) => (API.startsWith('/') ? `${API}${path}` : `${API}/api${path}`);

export type Outcome =
  | { status: 'signed-in' }
  | { status: 'code-needed' }
  | { status: 'done'; message: string }
  | { status: 'error'; message: string };

const failed = (message: string): Outcome => ({ status: 'error', message });
const OFFLINE = 'The server did not answer. Wait a moment, then try again.';

interface Reply {
  ok: boolean;
  code: number;
  /** The short-lived token of this sign-in has run out. */
  late: boolean;
  message: string;
  data: Record<string, unknown>;
}

async function send(path: string, body: unknown, token?: string): Promise<Reply> {
  const response = await fetch(endpoint(path), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...(token && { Authorization: `Bearer ${token}` }) },
    body: JSON.stringify(body),
  });
  const json = await response.json().catch(() => ({}));
  const details = Array.isArray(json.details) ? json.details.join(', ') : '';
  return {
    ok: response.ok,
    code: response.status,
    late: response.status === 401 && !!json.msg,
    message: details || json.message || json.error || '',
    data: json.data ?? {},
  };
}

/** Turns a reply into something the form can show. */
function settle({ ok, code, late, message, data }: Reply, refused: string): Outcome {
  if (ok && data.access_token && data.user) {
    localStorage.setItem('access_token', String(data.access_token));
    localStorage.setItem('refresh_token', String(data.refresh_token ?? ''));
    localStorage.setItem('user', JSON.stringify(data.user));
    noteUse();
    sessionStorage.removeItem('mfa_temp_token');
    return { status: 'signed-in' };
  }
  if (ok && data.mfa_required && data.temp_token) {
    sessionStorage.setItem('mfa_temp_token', String(data.temp_token));
    return { status: 'code-needed' };
  }
  if (ok) return { status: 'done', message };
  if (late) return failed('This sign-in took too long. Go back and log in again.');
  if (code === 401) return failed(refused);
  if (code === 429) return failed(`Too many attempts. Wait ${/hour/.test(message) ? 'an hour' : 'a minute'}, then try again.`);
  if (code === 502 || code === 504 || (code === 503 && !message.startsWith('MFA'))) return failed(OFFLINE);
  return failed(message || 'Something went wrong. Try again.');
}

async function attempt(call: () => Promise<Outcome>): Promise<Outcome> {
  try {
    return await call();
  } catch {
    return failed(OFFLINE);
  }
}

export const logIn = (email: string, password: string) =>
  attempt(async () =>
    settle(await send('/auth/login', { email, password }), 'That email and password do not match. Check both and try again.'),
  );

export const signUp = (name: string, email: string, password: string) =>
  attempt(async () => settle(await send('/auth/signup', { email, password, display_name: name }), 'The account was not created.'));

export const hasPendingCode = () => !!sessionStorage.getItem('mfa_temp_token');

export const confirmCode = (code: string) =>
  attempt(async () => {
    const token = sessionStorage.getItem('mfa_temp_token');
    if (!token) return failed('This sign-in took too long. Go back and log in again.');
    return settle(
      await send('/auth/mfa/verify-login', { totp_code: code }, token),
      'That code is not right. Each code works for 30 seconds, and each recovery code only once.',
    );
  });

export const requestReset = (email: string) =>
  attempt(async () => settle(await send('/auth/forgot-password', { email }), 'The email was not sent.'));

/** The email link carries a short-lived token after the # in the address. */
export function readResetToken() {
  const values = new URLSearchParams(window.location.hash.slice(1));
  return values.get('type') === 'recovery' ? values.get('access_token') : null;
}

export const saveNewPassword = (token: string, password: string) =>
  attempt(async () => settle(await send('/auth/reset-password', { access_token: token, password }), 'This link has expired. Ask for a new one.'));

const WANTED = 'wanted_page';
/** The part of the login address that names the page to open, kept while the person is at Google. */
export const wantedPage = () => sessionStorage.getItem(WANTED) ?? '';

/** Google sign-in needs the Supabase library, so it loads on the first click. */
export async function continueWithGoogle() {
  sessionStorage.setItem(WANTED, window.location.search);
  const { supabase } = await import('./supabase');
  const { error } = await supabase.auth.signInWithOAuth({
    provider: 'google',
    options: {
      redirectTo: `${window.location.origin}/auth/callback`,
      // Lets people with several Google accounts choose one, without asking for consent every time.
      queryParams: { prompt: 'select_account' },
    },
  });
  if (error) throw error;
}

const UNFINISHED = 'Google sign-in did not finish. Try again, or use your email.';

/** Finishes a Google sign-in after Google has sent the person back here. */
export const finishGoogle = (search: string) =>
  attempt(async () => {
    const query = new URLSearchParams(search);
    if (query.get('error') === 'access_denied') return failed('You cancelled the sign-in with Google. Nothing has changed.');
    if (query.get('error')) return failed(UNFINISHED);
    const { supabase } = await import('./supabase');
    // The library reads the code from the address by itself. Asking for the session waits for that.
    let { session } = (await supabase.auth.getSession()).data;
    const code = query.get('code');
    if (!session && code) ({ session } = (await supabase.auth.exchangeCodeForSession(code)).data);
    if (!session) return failed(UNFINISHED);
    return settle(await send('/auth/google', { access_token: session.access_token }), UNFINISHED);
  });

const NOTE = 'login_note';
/** Something the login page should say, from a page that sends people there. */
export const leaveLoginNote = (message: string) => sessionStorage.setItem(NOTE, message);
export function takeLoginNote() {
  const note = sessionStorage.getItem(NOTE) ?? '';
  sessionStorage.removeItem(NOTE);
  return note;
}

/**
 * Fetches the code of a page that is about to open.
 *
 * The signed-in pages load as a new document, so the router cannot do this. The files never
 * change under the same name, and the browser keeps them.
 */
export async function prepare(page: string) {
  if ((navigator as { connection?: { saveData?: boolean } }).connection?.saveData) return;
  try {
    const html = await (await fetch(page)).text();
    const files = new Set(html.match(/\/_next\/static\/[^"'\\\s]+?\.(?:js|css|woff2)/g));
    files.forEach((file) => fetch(file, { priority: 'low' }).catch(() => {}));
  } catch {
    // The page still loads when it opens, only later.
  }
}

/** The free server sleeps when idle. Waking it early hides most of the wait. */
export function wakeServer() {
  fetch(endpoint('/health/live'), { cache: 'no-store' }).catch(() => {});
}

export interface Person {
  id: string;
  email: string;
  display_name: string;
  role?: string;
}

let known: { stored: string | null; person: Person | null } = { stored: null, person: null };

/** Who is signed in on this device, or null. Returns the same object until it changes. */
export function readPerson(): Person | null {
  const stored = localStorage.getItem('access_token') && localStorage.getItem('user');
  if (stored !== known.stored) {
    let person = null;
    try {
      person = stored ? (JSON.parse(stored) as Person) : null;
    } catch {
      // An unreadable value counts as signed out.
    }
    known = { stored, person };
  }
  return known.person;
}

/** Shows a changed name in every open tab. */
export function savePerson({ id, email, display_name, role }: Person) {
  localStorage.setItem('user', JSON.stringify({ id, email, display_name, role }));
  // Browsers send this event to the other tabs only.
  window.dispatchEvent(new Event('storage'));
}

const LAST_USE = 'last_use';
export const noteUse = () => localStorage.setItem(LAST_USE, String(Date.now()));
/** How long nobody has used the app in this browser, in any tab. */
export function idleMs() {
  const last = Number(localStorage.getItem(LAST_USE));
  if (!last) noteUse();
  return last ? Date.now() - last : 0;
}

export async function signOut() {
  const token = localStorage.getItem('access_token');
  const withGoogle = Object.keys(localStorage).some((key) => key.startsWith('sb-'));
  ['access_token', 'refresh_token', 'user', LAST_USE].forEach((key) => localStorage.removeItem(key));
  await Promise.allSettled([
    token && send('/auth/logout', {}, token),
    withGoogle && import('./supabase').then(({ supabase }) => supabase.auth.signOut({ scope: 'local' })),
  ]);
}

/** The page of this app to open after signing in. An address elsewhere leads to the dashboard. */
export function pageAfterLogin(search: string) {
  const next = new URLSearchParams(search).get('next');
  const { origin } = window.location;
  try {
    const target = new URL(next ?? '/dashboard', origin);
    if (target.origin === origin) return target.pathname + target.search;
  } catch {
    // Not an address at all.
  }
  return '/dashboard';
}
