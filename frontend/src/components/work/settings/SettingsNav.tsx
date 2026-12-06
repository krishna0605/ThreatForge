'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';

const PAGES = [
  ['/settings', 'General'],
  ['/settings/security', 'Security'],
  ['/settings/notifications', 'Notifications'],
  ['/settings/api-keys', 'API keys'],
];

export default function SettingsNav() {
  const pathname = usePathname();
  // The activity belongs to security.
  const current = pathname === '/settings/activity' ? '/settings/security' : pathname;
  return (
    <nav aria-label="Settings" className="mb-4 flex flex-wrap gap-1 max-sm:gap-0">
      {PAGES.map(([href, name]) => (
        <Link key={href} href={href} aria-current={current === href ? (current === pathname ? 'page' : 'true') : undefined} className="choice max-sm:px-2.5">
          {name}
        </Link>
      ))}
    </nav>
  );
}
