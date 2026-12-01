'use client';

import Link from 'next/link';
import { BookOpen, LogOut } from 'lucide-react';
import { leaveWorkspace, usePerson } from './Session';

/** The quiet last line of every signed-in page. */
export default function WorkFooter() {
  const person = usePerson();
  if (!person) return null;
  return (
    <footer className="wrap flex flex-wrap items-center justify-between gap-x-6 gap-y-2 pt-8 pb-10 text-sm text-body print:hidden">
      <p className="min-w-0 truncate">Signed in as {person.email}</p>
      <div className="flex gap-6">
        <Link href="/documentation" className="inline-flex min-h-6 items-center gap-1.5 hover:text-accent">
          <BookOpen size={16} strokeWidth={1.75} />
          Documentation
        </Link>
        <button type="button" onClick={leaveWorkspace} className="inline-flex min-h-6 items-center gap-1.5 hover:text-accent">
          <LogOut size={16} strokeWidth={1.75} />
          Log out
        </button>
      </div>
    </footer>
  );
}
