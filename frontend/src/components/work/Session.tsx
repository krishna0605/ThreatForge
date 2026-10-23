'use client';

import { useEffect, useSyncExternalStore } from 'react';
import { useSecurityChoices } from '@/lib/account';
import { idleMs, noteUse, readPerson, signOut } from '@/lib/session';

const subscribe = (notify: () => void) => {
  window.addEventListener('storage', notify);
  return () => window.removeEventListener('storage', notify);
};

/** The person who is signed in, null when nobody is, and undefined until the browser has looked. */
export const usePerson = () => useSyncExternalStore(subscribe, readPerson, () => undefined);

/** Shows its pages to people who are signed in and sends everyone else to the login page. */
export default function Session({ children }: { children: React.ReactNode }) {
  const person = usePerson();

  useEffect(() => {
    if (person !== null) return;
    const { pathname, search } = window.location;
    window.location.replace(`/login?next=${encodeURIComponent(pathname + search)}`);
  }, [person]);

  if (!person) return <div role="status" aria-label="Opening your workspace" className="min-h-screen" />;
  return children;
}
