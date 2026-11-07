import Link from 'next/link';
import ScanWord from './footer/ScanWord';
import Start from './footer/Start';
import { Mark } from './Logo';

export const USER_GUIDE =
  'https://threatforge.notion.site/user_guide-307c54ff4fff807485b9e2b5f522cfaa?source=copy_link';

const GROUPS = [
  {
    name: 'Platform',
    links: [
      { href: '/#scan-types', label: 'What you can scan' },
      { href: '/#walkthrough', label: 'Inside a scan' },
      { href: '/#workspace', label: 'Analyst workspace' },
      { href: '/#engine', label: 'Behind the engine' },
    ],
  },
  {
    name: 'Guides',
    links: [
      { href: '/documentation', label: 'Documentation' },
      { href: '/documentation/detection', label: 'Detection guide' },
      { href: '/documentation/api', label: 'API reference' },
      { href: USER_GUIDE, label: 'User guide' },
    ],
  },
  {
    name: 'ThreatForge',
    links: [
      { href: '/vision', label: 'Vision' },
      { href: '/about', label: 'About us' },
    ],
  },
];

export default function SiteFooter() {
  return (
    <footer className="border-t border-line print:hidden">
      <div className="wrap flex flex-col gap-6 py-10 text-[0.9375rem] md:flex-row md:items-center">
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
          <Link href="/" aria-label="ThreatForge home">
            <Wordmark small />
          </Link>
          <span className="text-mute">© 2026 Krishna Kapoor</span>
        </div>
        <ul className="flex flex-wrap gap-x-7 gap-y-3 md:ml-auto">
          {LINKS.map(({ href, label }) => (
            <li key={href}>
              <Link href={href} className="hover:text-accent">
                {label}
              </Link>
            </li>
          ))}
          <li>
            <a href={USER_GUIDE} target="_blank" rel="noopener" className="hover:text-accent">
              User guide
            </a>
          </li>
        </ul>
      </div>
    </footer>
  );
}
