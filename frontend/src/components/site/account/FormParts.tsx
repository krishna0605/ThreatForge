'use client';

import { useEffect, useState, useSyncExternalStore } from 'react';
import { CircleAlert, LoaderCircle } from 'lucide-react';
import { continueWithGoogle } from '@/lib/session';

export function ErrorNote({ message }: { message: string }) {
  return (
    <div role="alert">
      {message && (
        <p className="appear flex items-start gap-2.5 rounded-[10px] bg-danger-soft px-3.5 py-3 text-[0.9375rem] leading-6 text-danger">
          <CircleAlert size={18} strokeWidth={1.75} className="mt-[3px] shrink-0" />
          {message}
        </p>
      )}
    </div>
  );
}

const never = () => () => {};

/**
 * The button for a form, with a note when the server needs time to start.
 *
 * It waits for the code of the page. Without that code the browser would send the form by
 * itself, and the password would end up in the address.
 */
export function SubmitButton({ busy, children }: { busy: boolean; children: React.ReactNode }) {
  const ready = useSyncExternalStore(never, () => true, () => false);
  return (
    <>
      <button type="submit" disabled={!ready} aria-disabled={busy} className="btn btn-main w-full">
        {busy && <LoaderCircle size={18} strokeWidth={2} className="animate-spin" />}
        {children}
      </button>
      {busy && <SlowNote />}
    </>
  );
}

function SlowNote() {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), 4000);
    return () => clearTimeout(timer);
  }, []);
  return (
    <p role="status" className="text-center text-sm text-mute">
      {slow && 'The server was asleep and is starting. This can take up to a minute.'}
    </p>
  );
}

export function GoogleButton({ onError }: { onError: (message: string) => void }) {
  const [busy, setBusy] = useState(false);
  const start = async () => {
    setBusy(true);
    try {
      await continueWithGoogle();
    } catch {
      onError('Google sign-in did not open. Try again, or use your email.');
      setBusy(false);
    }
  };
  return (
    <>
      <button type="button" onClick={start} aria-disabled={busy} className="btn btn-google w-full">
        <svg viewBox="0 0 24 24" aria-hidden className="size-[18px]">
          <path fill="#4285F4" d="M23.5 12.27c0-.85-.08-1.66-.22-2.45H12v4.64h6.45a5.52 5.52 0 0 1-2.39 3.62v3h3.87c2.26-2.09 3.57-5.16 3.57-8.81Z" />
          <path fill="#34A853" d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.87-3c-1.07.72-2.45 1.14-4.06 1.14-3.13 0-5.78-2.11-6.72-4.95H1.28v3.1A12 12 0 0 0 12 24Z" />
          <path fill="#FBBC05" d="M5.28 14.28a7.2 7.2 0 0 1 0-4.56v-3.1h-4a12 12 0 0 0 0 10.76l4-3.1Z" />
          <path fill="#EA4335" d="M12 4.77c1.76 0 3.34.6 4.59 1.8l3.43-3.44A11.5 11.5 0 0 0 12 0 12 12 0 0 0 1.28 6.62l4 3.1C6.22 6.88 8.87 4.77 12 4.77Z" />
        </svg>
        Continue with Google
      </button>
      <div className="flex items-center gap-4 text-sm text-mute before:h-px before:flex-1 before:bg-line after:h-px after:flex-1 after:bg-line">
        or with your email
      </div>
    </>
  );
}
