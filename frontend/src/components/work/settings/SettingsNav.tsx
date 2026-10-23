'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';

const PAGES = [
  ['/settings', 'Profile'],
  ['/settings/security', 'Security'],
  ['/settings/notifications', 'Notifications'],
  ['/settings/api-keys', 'API keys'],
  ['/settings/activity', 'Activity'],
];

export default function SettingsNav() {
  const pathname = usePathname();
  return (
    <nav aria-label="Settings" className="mb-4 flex flex-wrap gap-1">
      {PAGES.map(([href, name]) => (
        <Link key={href} href={href} aria-current={pathname === href ? 'page' : undefined} className="choice">
          {name}
        </Link>
      ))}
    </nav>
  );
}
