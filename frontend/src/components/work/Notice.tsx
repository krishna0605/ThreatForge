'use client';

import { useEffect, useState } from 'react';
import { CircleAlert, CircleCheck } from 'lucide-react';
import { ApiError } from '@/lib/api';

interface Message {
  text: string;
  bad?: boolean;
}

const EVENT = 'threatforge:notice';
const STAYS_MS = 5000;

/** Shows a short message at the bottom of the page. */
export function say(text: string, bad = false) {
  window.dispatchEvent(new CustomEvent<Message>(EVENT, { detail: { text, bad } }));
}

/** What to show for a caught error. Only refusals from the backend are written for people. */
export const reasonOf = (error: unknown, otherwise: string) =>
  error instanceof ApiError && error.status >= 400 && error.status < 500 ? error.message : otherwise;

export default function Notice() {
  const [message, setMessage] = useState<Message | null>(null);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    const show = (event: Event) => {
      setMessage((event as CustomEvent<Message>).detail);
      clearTimeout(timer);
      timer = setTimeout(() => setMessage(null), STAYS_MS);
    };
    window.addEventListener(EVENT, show);
    return () => {
      clearTimeout(timer);
      window.removeEventListener(EVENT, show);
    };
  }, []);

  const Icon = message?.bad ? CircleAlert : CircleCheck;
  return (
    <div role="status" className="pointer-events-none fixed inset-x-4 bottom-6 z-50 flex justify-center">
      {message && (
        <p className="panel over appear flex max-w-md items-start gap-2.5 px-4 py-3 text-ink">
          <Icon size={18} strokeWidth={1.75} className={`mt-[3px] shrink-0 ${message.bad ? 'text-danger' : 'text-good'}`} />
          {message.text}
        </p>
      )}
    </div>
  );
}
