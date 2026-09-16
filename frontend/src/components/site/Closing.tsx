import Link from 'next/link';
import { ArrowRight } from 'lucide-react';

export default function Closing() {
  return (
    <section className="border-t border-line">
      <div className="wrap flex flex-wrap items-center justify-between gap-6 py-16 lg:py-20">
        <h2 className="title">
          Explore <em>ThreatForge</em>
        </h2>
        <Link href="/#scan-types" className="btn btn-main">
          See what you can scan
          <ArrowRight size={18} strokeWidth={1.75} />
        </Link>
      </div>
    </section>
  );
}
