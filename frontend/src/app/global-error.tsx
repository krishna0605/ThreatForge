'use client';

import { useEffect } from 'react';

/** Shown when not even the layout of a page could load, so it brings its own look. */
export default function GlobalError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <html lang="en" style={{ colorScheme: 'light dark' }}>
      <body style={{ display: 'grid', placeItems: 'center', minHeight: '100vh', margin: 0, padding: 20, boxSizing: 'border-box', fontFamily: 'system-ui, sans-serif', textAlign: 'center' }}>
        <main>
          <h1 style={{ fontSize: 28, fontWeight: 600, letterSpacing: '-0.03em' }}>ThreatForge did not load</h1>
          <p>Try again. If it keeps happening, come back in a few minutes.</p>
          <button
            type="button"
            onClick={reset}
            style={{ marginTop: 12, padding: '12px 20px', border: 0, borderRadius: 10, background: '#204fff', color: '#fff', font: 'inherit', fontWeight: 500, cursor: 'pointer' }}
          >
            Try again
          </button>
        </main>
      </body>
    </html>
  );
}
