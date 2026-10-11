'use client';

import { useRouter } from 'next/navigation';
import { useEffect, useRef } from 'react';
import { LoaderCircle } from 'lucide-react';
import { finishGoogle } from '@/lib/session';

export default function GoogleReturn() {
  const router = useRouter();
  const startedRef = useRef(false);

  useEffect(() => {
    // A code from Google works only once, so this must not run twice.
    if (startedRef.current) return;
    startedRef.current = true;
    finishGoogle(window.location.search).then(({ status }) => {
      const page = { 'signed-in': '/dashboard', 'code-needed': '/login?mfa=google' }[status as string];
      router.replace(page ?? '/login?error=auth_failed');
    });
  }, [router]);

  return (
    <p role="status" className="flex items-center gap-3">
      <LoaderCircle size={20} strokeWidth={1.75} className="animate-spin text-accent" />
      This takes a moment
    </p>
  );
}
