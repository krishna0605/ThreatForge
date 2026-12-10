/**
 * Asks for the data of a page while its code is still loading.
 *
 * The script stands at the top of every signed-in page. Each answer is handed out once, so
 * nothing is asked for twice and nothing old is shown later.
 */

interface Early {
  answer: Promise<Response>;
  /** The content, as soon as it is there. */
  data?: unknown;
}

import { apiUrl } from './address';

declare global {
  interface Window {
    early?: Record<string, Early | undefined>;
  }
}

/** The addresses each page needs first. They have to match what the page asks for later. */
function askEarly(api: string) {
  const token = localStorage.getItem('access_token');
  if (!token) return;
  const { pathname, search } = window.location;
  const [, kind, id] = /^\/(scans|reports|rules)\/([0-9a-f-]{36})$/.exec(pathname) ?? [];
  const list = 'sort=newest&page=1&per_page=15';
  const needs: Record<string, string[]> = {
    '/dashboard': [`/dashboard/overview?offset=${-new Date().getTimezoneOffset()}`, '/scans?per_page=5'],
    '/scans': [`/scans?${list}`],
    '/reports': [`/reports?${list}`],
    '/rules': ['/rules'],
    '/threats/feed': ['/threats/findings'],
    '/threats/feed?show=attacks': ['/threats/attacks?q=&ransomware=false&page=1&per_page=15'],
    '/threats/map': ['/threats/places'],
    '/research/results': ['/research/results'],
    '/research/datasets': ['/research/datasets'],
    '/settings': ['/auth/me'],
    '/settings/security': ['/auth/me', '/security/sessions', '/security/allowlist'],
    '/settings/notifications': ['/notifications/preferences'],
    '/settings/api-keys': ['/api-keys'],
    '/settings/activity': ['/security/activity'],
  };
  const paths = ['/security/preferences', '/notifications/unread-count', ...(needs[pathname + search] ?? [])];
  if (id) paths.push(`/${kind === 'rules' ? kind : 'scans'}/${id}`);
  window.early = {};
  for (const path of paths) {
    const answer = fetch(api + path, { headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` } });
    const early: Early = { answer };
    window.early[path] = early;
    // Whoever takes the answer deals with a refusal or a lost connection.
    answer.then((response) => (response.ok ? response.clone().json() : undefined)).then((data) => (early.data = data), () => {});
  }
}

export const EARLY_SCRIPT = `(${askEarly})(${JSON.stringify(apiUrl(''))})`;

const kept = (path: string) => (typeof window === 'undefined' ? undefined : window.early?.[path]);

/** The answer to a request that was already sent, whether it is there yet or not. */
export function takeEarly(path: string) {
  const early = kept(path);
  if (early) window.early![path] = undefined;
  return early?.answer;
}

/** The content of an answer that has already arrived. */
export function takeEarlyData(path: string) {
  const data = kept(path)?.data;
  if (data) window.early![path] = undefined;
  return data;
}
