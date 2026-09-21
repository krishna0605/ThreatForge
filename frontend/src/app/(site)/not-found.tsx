import type { Metadata } from 'next';
import Link from 'next/link';
import SphereArt from '@/components/site/artwork/SphereArt';

export const metadata: Metadata = { title: 'Page not found' };

export default function NotFound() {
  return (
    <section className="wrap flex min-h-[calc(100svh-180px)] flex-col items-center justify-center py-16 text-center">
      <div
        aria-hidden
        className="flex items-center justify-center text-[clamp(7rem,24vw,18rem)] leading-none font-[560] tracking-[-0.06em] text-ink"
      >
        4
        <SphereArt controls={false} className="-mx-[0.12em] w-[clamp(150px,30vw,400px)]" />4
      </div>
      <h1 className="title mt-6">
        Page not <em>found</em>
      </h1>
      <p className="lead mt-4">The address may have changed, or it may never have existed.</p>
      <div className="mt-8 flex flex-wrap justify-center gap-3">
        <Link href="/" className="btn btn-main">
          Back to home
        </Link>
        <Link href="/documentation" className="btn btn-quiet">
          Read the docs
        </Link>
      </div>
    </section>
  );
}
