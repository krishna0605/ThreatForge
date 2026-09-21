'use client';

import { useEffect } from 'react';
import { RotateCw } from 'lucide-react';

export default function SiteError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <section className="wrap flex min-h-[60svh] flex-col items-center justify-center py-16 text-center">
      <h1 className="title">
        This page did not <em>load</em>
      </h1>
      <p className="lead mt-4">Try again. If it keeps happening, reload the page in a few minutes.</p>
      <button type="button" onClick={reset} className="btn btn-main mt-8">
        <RotateCw size={18} strokeWidth={1.75} />
        Try again
      </button>
    </section>
  );
}
