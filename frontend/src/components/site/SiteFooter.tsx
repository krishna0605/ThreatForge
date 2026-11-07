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
    <footer className="stage print:hidden">
      <div className="wrap">
        <div className="flex flex-col gap-x-16 gap-y-14 lg:flex-row lg:justify-between">
          <Start />
          <nav aria-label="Footer" className="grid grid-cols-2 gap-x-10 gap-y-10 sm:flex sm:gap-x-16">
            {GROUPS.map(({ name, links }) => (
              <div key={name}>
                <p id={`footer-${name}`} className="font-medium text-white">
                  {name}
                </p>
                <ul aria-labelledby={`footer-${name}`} className="mt-3">
                  {links.map(({ href, label }) => (
                    <li key={href}>
                      <Link href={href} {...(href === USER_GUIDE && { target: '_blank', rel: 'noopener' })} className="stage-link">
                        {label}
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </nav>
        </div>
        <ScanWord />
        <div className="stage-end">
          <Link href="/" aria-label="ThreatForge home" className="text-white">
            <Mark className="h-6 w-[23px]" />
          </Link>
          <span>© 2026 Krishna Kapoor</span>
        </div>
      </div>
    </footer>
  );
}
