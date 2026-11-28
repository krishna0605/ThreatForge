/**
 * Asks for the data of a page while its code is still loading.
 *
 * The script stands at the top of every signed-in page. `takeEarly` hands its answers to the
 * first request for the same address, so nothing is asked for twice.
 */

declare global {
  interface Window {
    early?: Record<string, Promise<Response> | undefined>;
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

const base = process.env.NEXT_PUBLIC_API_URL || '/api/proxy';
export const EARLY_SCRIPT = `(${askEarly})(${JSON.stringify(base.startsWith('/') ? base : `${base}/api`)})`;

export function takeEarly(path: string) {
  const answer = window.early?.[path];
  if (answer) window.early![path] = undefined;
  return answer;
}
