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

export default function ResearchNav() {
  const pathname = usePathname();
  return (
    <nav aria-label="Research" className="mb-4 flex flex-wrap gap-1">
      {PAGES.map(([href, name]) => (
        <Link key={href} href={href} aria-current={pathname === href ? 'page' : undefined} className="choice">
          {name}
        </Link>
      ))}
    </nav>
  );
}
