'use client';

import { useRouter } from 'next/navigation';
import { useEffect, useRef } from 'react';
import { LoaderCircle } from 'lucide-react';
import { finishGoogle, leaveLoginNote, pageAfterLogin, prepare, wantedPage } from '@/lib/session';

export default function GoogleReturn() {
  const router = useRouter();
  const startedRef = useRef(false);

  useEffect(() => {
    // A code from Google works only once, so this must not run twice.
    if (startedRef.current) return;
    startedRef.current = true;
    const wanted = wantedPage();
    prepare(pageAfterLogin(wanted));
    finishGoogle(window.location.search).then((result) => {
      if (result.status === 'signed-in') return router.replace(pageAfterLogin(wanted));
      if (result.status === 'error') leaveLoginNote(result.message);
      const query = new URLSearchParams(wanted);
      query.delete('mfa');
      if (result.status === 'code-needed') query.set('mfa', 'google');
      router.replace(`/login?${query}`);
    });
  }, [router]);

  return (
    <p role="status" className="flex items-center gap-3">
      <LoaderCircle size={20} strokeWidth={1.75} className="animate-spin text-accent" />
      This takes a moment
    </p>
  );
}
