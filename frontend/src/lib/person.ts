/** Who is signed in on this device. Every signed-in page needs this, so it stays small. */

import { apiUrl } from './address';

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
    token && fetch(apiUrl('/auth/logout'), { method: 'POST', headers: { Authorization: `Bearer ${token}` } }),
    withGoogle && import('./supabase').then(({ supabase }) => supabase.auth.signOut({ scope: 'local' })),
  ]);
}
