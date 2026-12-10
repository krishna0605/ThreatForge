const BASE = process.env.NEXT_PUBLIC_API_URL || '/api/proxy';

/** The full address of a request. The proxy adds /api itself, a direct backend address needs it here. */
export const apiUrl = (path: string) => (BASE.startsWith('/') ? `${BASE}${path}` : `${BASE}/api${path}`);
