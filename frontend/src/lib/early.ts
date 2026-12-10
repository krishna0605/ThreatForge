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
  const page = window.location.pathname;
  const one = /^\/(?:scans|reports)\/([0-9a-f-]{36})$/.exec(page);
  const paths = ['/security/preferences', '/notifications/unread-count'];
  if (page === '/dashboard') paths.push(`/dashboard/overview?offset=${-new Date().getTimezoneOffset()}`, '/scans?per_page=5');
  if (page === '/rules') paths.push('/rules');
  if (one) paths.push(`/scans/${one[1]}`);
  window.early = {};
  for (const path of paths) {
    const answer = fetch(api + path, { headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` } });
    // Whoever takes the answer deals with a lost connection.
    answer.catch(() => {});
    window.early[path] = answer;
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
