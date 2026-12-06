'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';

const PAGES = [
  ['/research', 'Overview'],
  ['/research/results', 'Results'],
  ['/research/error-analysis', 'Mistakes'],
  ['/research/explainability', 'Explanations'],
  ['/research/experiments', 'Experiments'],
  ['/research/datasets', 'Datasets'],
];

/** The parts of the research pages in one panel each. The overview leads to them with cards of its own. */
export default function ResearchPages({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  if (pathname === '/research') return children;
  return (
    <>
      <nav aria-label="Research" className="mb-4 flex flex-wrap gap-1">
        {PAGES.map(([href, name]) => (
          <Link key={href} href={href} aria-current={pathname === href ? 'page' : undefined} className="choice">
            {name}
          </Link>
        ))}
      </nav>
      <div className="panel overflow-hidden">{children}</div>
    </>
  );
}
