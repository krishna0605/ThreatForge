'use client';

import { useEffect } from 'react';
import { CircleAlert, RotateCw } from 'lucide-react';
import { Blank } from '@/components/work/States';

export default function WorkError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <section className="flex min-h-[50svh] flex-col items-center justify-center py-16 text-center">
      <h1 className="page-title">
        This page did not load
      </h1>
      <p className="mt-2">Try again. If it keeps happening, reload the page in a few minutes.</p>
      <button type="button" onClick={reset} className="btn btn-main btn-small mt-6">
        <RotateCw size={18} strokeWidth={1.75} />
        Try again
      </button>
    </section>
  );
}
