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

/** Signs out. A full page load also drops everything that was kept in memory. */
export async function leaveWorkspace() {
  await signOut();
  window.location.replace('/login');
}

/** Shows its pages to people who are signed in and sends everyone else to the login page. */
export default function Session({ children }: { children: React.ReactNode }) {
  const person = usePerson();

  useEffect(() => {
    if (person !== null) return;
    const { pathname, search } = window.location;
    window.location.replace(`/login?next=${encodeURIComponent(pathname + search)}`);
  }, [person]);

  if (!person) {
    return (
      <div role="status" aria-label="Opening your workspace">
        <div className="waiting h-64 rounded-3xl" />
        <div className="waiting mt-6 h-[60vh] rounded-3xl" />
      </div>
    );
  }
  return (
    <>
      <IdleWatch />
      {children}
    </>
  );
}

const LOOK_EVERY_MS = 10_000;
const SIGNS_OF_USE = ['pointerdown', 'keydown', 'wheel', 'touchmove'];

/** Signs the person out after the time they chose in the settings. Use in one tab counts for all of them. */
function IdleWatch() {
  const { data: choices } = useSecurityChoices();
  const minutes = choices?.session_timeout_enabled ? choices.session_timeout_minutes : 0;

  useEffect(() => {
    if (!minutes) return;
    let used = false;
    let leaving = false;
    const note = () => {
      used = true;
    };
    const look = async () => {
      if (leaving) return;
      if (idleMs() >= minutes * 60_000) {
        leaving = true;
        const { pathname, search } = window.location;
        await signOut();
        window.location.replace(`/login?idle=1&next=${encodeURIComponent(pathname + search)}`);
      } else if (used) {
        used = false;
        noteUse();
      }
    };
    // A page that was closed for too long must not count its opening as use, so look before listening.
    look();
    const timer = setInterval(look, LOOK_EVERY_MS);
    // Browsers slow timers down in the background, so look again when the tab comes back.
    document.addEventListener('visibilitychange', look);
    SIGNS_OF_USE.forEach((name) => window.addEventListener(name, note, { passive: true }));
    return () => {
      clearInterval(timer);
      document.removeEventListener('visibilitychange', look);
      SIGNS_OF_USE.forEach((name) => window.removeEventListener(name, note));
    };
  }, [minutes]);
  return null;
}
