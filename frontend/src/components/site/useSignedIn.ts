import { useSyncExternalStore } from 'react';

const subscribe = (notify: () => void) => {
  window.addEventListener('storage', notify);
  return () => window.removeEventListener('storage', notify);
};
const hasSession = () => !!localStorage.getItem('access_token');

/** Only decides which link to show. The app itself still checks the session. */
export const useSignedIn = () => useSyncExternalStore(subscribe, hasSession, () => false);
