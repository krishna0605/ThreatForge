'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import { BookOpen, ChartSpline, ChevronDown, Layers, Menu, ScanLine, Workflow, X } from 'lucide-react';
import ThemeSwitch from './ThemeSwitch';
import { Wordmark } from './Logo';
import { useSignedIn } from './useSignedIn';

const PLATFORM = [
  { href: '/#scan-types', label: 'What you can scan', icon: ScanLine },
  { href: '/#walkthrough', label: 'Inside a scan', icon: Workflow },
  { href: '/#workspace', label: 'Analyst workspace', icon: ChartSpline },
  { href: '/#engine', label: 'Behind the engine', icon: Layers },
  { href: '/documentation/detection', label: 'Detection guide', icon: BookOpen },
];
const PAGES = [
  { href: '/vision', label: 'Vision' },
  { href: '/about', label: 'About us' },
  { href: '/documentation', label: 'Documentation' },
];

const subscribe = (notify: () => void) => {
  window.addEventListener('storage', notify);
  return () => window.removeEventListener('storage', notify);
};
/** Only decides which link to show. The app itself still checks the session. */
const hasSession = () => !!localStorage.getItem('access_token');

export default function SiteHeader() {
  const pathname = usePathname();
  const signedIn = useSyncExternalStore(subscribe, hasSession, () => false);
  const [menu, setMenu] = useState<'none' | 'platform' | 'mobile'>('none');
  const headerRef = useRef<HTMLElement>(null);
  const close = () => setMenu('none');

  // Reset emails can open the home page. Take them to the right form.
  useEffect(() => {
    if (window.location.hash.includes('type=recovery') && window.location.pathname !== '/reset-password') {
      window.location.replace(`/reset-password${window.location.hash}`);
    }
  }, []);

  useEffect(() => {
    if (menu === 'none') return;
    const onKey = (event: KeyboardEvent) => event.key === 'Escape' && close();
    const onPointer = (event: PointerEvent) => {
      if (!headerRef.current?.contains(event.target as Node)) close();
    };
    document.addEventListener('keydown', onKey);
    document.addEventListener('pointerdown', onPointer);
    return () => {
      document.removeEventListener('keydown', onKey);
      document.removeEventListener('pointerdown', onPointer);
    };
  }, [menu]);

  const current = (href: string) => (pathname === href || pathname.startsWith(`${href}/`) ? 'page' : undefined);
  const open = menu === 'mobile';

  return (
    <header
      ref={headerRef}
      onBlur={(event) => !event.currentTarget.contains(event.relatedTarget) && event.relatedTarget && close()}
      className="sticky top-3 z-30 mx-auto w-[min(100%-24px,1320px)] print:hidden"
    >
      <div className="glass flex h-16 items-center justify-between gap-3 rounded-[18px] pr-3 pl-5">
        <Link href="/" aria-label="ThreatForge home" onClick={close} className="rounded-md">
          <Wordmark />
        </Link>

        <nav aria-label="Main" className="hidden items-center gap-1 text-[0.9375rem] font-medium text-ink lg:flex">
          <div className="relative">
            <button
              type="button"
              aria-expanded={menu === 'platform'}
              aria-controls="platform-menu"
              onClick={() => setMenu(menu === 'platform' ? 'none' : 'platform')}
              className="flex h-10 items-center gap-1.5 rounded-[10px] px-3.5 hover:text-accent"
            >
              Platform
              <ChevronDown
                size={15}
                strokeWidth={1.75}
                className={`transition-transform ${menu === 'platform' ? 'rotate-180' : ''}`}
              />
            </button>
            {menu === 'platform' && (
              <ul id="platform-menu" className="panel appear absolute top-[52px] left-0 w-60 p-2">
                {PLATFORM.map(({ href, label, icon: Icon }) => (
                  <li key={href}>
                    <Link
                      href={href}
                      onClick={close}
                      className="flex items-center gap-3 rounded-[10px] px-3 py-2.5 hover:bg-tint hover:text-accent"
                    >
                      <Icon size={18} strokeWidth={1.75} className="text-mute" />
                      {label}
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </div>
          {PAGES.map(({ href, label }) => (
            <Link
              key={href}
              href={href}
              aria-current={current(href)}
              className="flex h-10 items-center rounded-[10px] px-3.5 hover:text-accent aria-[current]:text-accent"
            >
              {label}
            </Link>
          ))}
        </nav>

        <div className="flex items-center gap-1.5">
          <ThemeSwitch />
          <Link
            href={signedIn ? '/dashboard' : '/login'}
            className="hidden h-10 items-center rounded-[10px] px-3.5 text-[0.9375rem] font-medium text-ink hover:text-accent sm:flex"
          >
            {signedIn ? 'Dashboard' : 'Log in'}
          </Link>
          {!signedIn && (
            <Link href="/signup" className="btn btn-main btn-small max-[479px]:hidden">
              Get started
            </Link>
          )}
          <button
            type="button"
            aria-label={open ? 'Close menu' : 'Open menu'}
            aria-expanded={open}
            aria-controls="mobile-menu"
            onClick={() => setMenu(open ? 'none' : 'mobile')}
            className="grid size-10 place-items-center rounded-[10px] text-ink hover:bg-tint lg:hidden"
          >
            {open ? <X size={20} strokeWidth={1.75} /> : <Menu size={20} strokeWidth={1.75} />}
          </button>
        </div>
      </div>

      {open && (
        <nav
          id="mobile-menu"
          aria-label="Main"
          className="panel appear absolute inset-x-0 top-[72px] max-h-[calc(100dvh-96px)] overflow-y-auto p-3 text-ink lg:hidden"
        >
          <ul className="font-medium">
            {[...PAGES, { href: signedIn ? '/dashboard' : '/login', label: signedIn ? 'Dashboard' : 'Log in' }].map(
              ({ href, label }) => (
                <li key={href}>
                  <Link
                    href={href}
                    onClick={close}
                    aria-current={current(href)}
                    className="flex h-12 items-center rounded-[10px] px-3 text-lg hover:bg-tint aria-[current]:text-accent"
                  >
                    {label}
                  </Link>
                </li>
              ),
            )}
          </ul>
          <ul className="mt-2 border-t border-line pt-2">
            {PLATFORM.map(({ href, label, icon: Icon }) => (
              <li key={href}>
                <Link href={href} onClick={close} className="flex h-12 items-center gap-3 rounded-[10px] px-3 hover:bg-tint">
                  <Icon size={18} strokeWidth={1.75} className="text-mute" />
                  {label}
                </Link>
              </li>
            ))}
          </ul>
          {!signedIn && (
            <Link href="/signup" onClick={close} className="btn btn-main mt-2 w-full">
              Get started
            </Link>
          )}
        </nav>
      )}
    </header>
  );
}
