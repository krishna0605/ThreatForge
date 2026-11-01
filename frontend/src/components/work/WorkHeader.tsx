'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { BookOpen, ChevronDown, House, LogOut, Moon, Plus, Settings, Sun } from 'lucide-react';
import { useTheme } from 'next-themes';
import { Mark, Wordmark } from '@/components/site/Logo';
import { signOut } from '@/lib/session';
import Bell from './Bell';
import Finder from './Finder';
import Menu from './Menu';
import { usePerson } from './Session';
import { MAIN_PAGES, MORE_PAGES } from './places';

// Five entries have to fit next to each other on a phone.
const ON_PHONES = 'max-sm:px-1.5 max-sm:text-sm max-[350px]:px-1 max-[350px]:text-[0.8125rem]';

export default function WorkHeader() {
  const pathname = usePathname();
  const inside = (href: string) => pathname === href || pathname.startsWith(`${href}/`);
  const exploring = MORE_PAGES.some(({ href }) => inside(href));

  return (
    <header className="print:hidden sticky top-3 z-30 mx-auto w-[min(100%-24px,1320px)] max-md:top-2 max-md:w-[calc(100%-16px)]">
      <div className="glass grid grid-cols-[auto_1fr] items-center gap-x-3 rounded-[18px] px-3 md:h-16 md:grid-cols-[1fr_auto_1fr] md:pl-5">
        <Link href="/dashboard" aria-label="ThreatForge dashboard" className="justify-self-start rounded-md max-md:my-3 max-md:ml-1">
          <span className="hidden lg:flex">
            <Wordmark />
          </span>
          <span className="text-accent lg:hidden">
            <Mark />
          </span>
        </Link>

        <nav
          aria-label="Workspace"
          className="flex items-center justify-between gap-0.5 max-md:order-3 max-md:col-span-2 max-md:border-t max-md:border-line max-md:py-1.5 md:gap-1"
        >
          {MAIN_PAGES.map(({ href, title }) => (
            <Link key={href} href={href} aria-current={inside(href) ? 'page' : undefined} className={`choice text-ink ${ON_PHONES}`}>
              {title}
            </Link>
          ))}
          <Menu
            side="right"
            className="w-72 md:right-auto md:left-0"
            buttonClass={`choice ${ON_PHONES} ${exploring ? 'bg-tint text-accent' : 'text-ink'}`}
            button={
              <>
                Explore
                <ChevronDown size={15} strokeWidth={1.75} className="-mr-1 -ml-1 max-sm:hidden" />
              </>
            }
          >
            {() =>
              MORE_PAGES.map(({ href, title, about, icon: Icon }) => (
                <Link key={href} href={href} aria-current={inside(href) ? 'page' : undefined} className="menu-item">
                  <Icon size={18} strokeWidth={1.75} className="text-mute" />
                  <span>
                    <span className="block font-medium">{title}</span>
                    <span className="block text-sm text-mute">{about}</span>
                  </span>
                </Link>
              ))
            }
          </Menu>
        </nav>

        <div className="flex items-center gap-1 justify-self-end">
          <Finder />
          <Bell />
          <Account />
          <Link href="/scans/new" className="btn btn-main btn-small ml-1.5 max-lg:px-3.5" aria-label="New scan">
            <Plus size={18} strokeWidth={1.75} />
            <span className="max-lg:hidden">New scan</span>
          </Link>
        </div>
      </div>
    </header>
  );
}

function Account() {
  const person = usePerson();
  const { resolvedTheme, setTheme } = useTheme();
  if (!person) return <span className="tool" />;
  const name = person.display_name || person.email;
  const initials = name
    .split(/[\s@.]+/)
    .slice(0, 2)
    .map((part) => part[0])
    .join('')
    .toUpperCase();
  const leave = async () => {
    await signOut();
    // A full page load also drops everything that was kept in memory.
    window.location.replace('/login');
  };
  const dark = resolvedTheme === 'dark';

  return (
    <Menu
      label={`${initials}, account of ${name}`}
      className="w-64"
      buttonClass="tool"
      button={
        <span className="grid size-8 place-items-center rounded-full border border-line bg-tint text-[0.8125rem] font-medium text-accent">
          {initials}
        </span>
      }
    >
      {(close) => (
        <>
          <div className="mb-2 border-b border-line px-3 pt-1 pb-3">
            <p className="truncate font-medium text-ink">{name}</p>
            <p className="truncate text-sm text-mute">{person.email}</p>
          </div>
          <Link href="/settings" className="menu-item">
            <Settings size={18} strokeWidth={1.75} className="text-mute" />
            Settings
          </Link>
          <button type="button" onClick={() => { setTheme(dark ? 'light' : 'dark'); close(); }} className="menu-item">
            {dark ? <Sun size={18} strokeWidth={1.75} className="text-mute" /> : <Moon size={18} strokeWidth={1.75} className="text-mute" />}
            {dark ? 'Light theme' : 'Dark theme'}
          </button>
          <Link href="/documentation" className="menu-item">
            <BookOpen size={18} strokeWidth={1.75} className="text-mute" />
            Documentation
          </Link>
          <Link href="/" className="menu-item">
            <House size={18} strokeWidth={1.75} className="text-mute" />
            Home page
          </Link>
          <button type="button" onClick={leave} className="menu-item mt-2 border-t border-line">
            <LogOut size={18} strokeWidth={1.75} className="text-mute" />
            Log out
          </button>
        </>
      )}
    </Menu>
  );
}
