'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { ArrowUpRight } from 'lucide-react';
import { useSignedIn } from '../useSignedIn';

const FORMS = ['/login', '/signup', '/forgot-password', '/reset-password'];

/** The invitation at the end of a page. Forms do without it, they already have one thing to do. */
export default function Start() {
  const signedIn = useSignedIn();
  if (FORMS.includes(usePathname())) return null;
  return (
    <div>
      <h2 className="title text-white">
        {signedIn ? 'Start your next' : 'Start your first'} <em>scan</em>
      </h2>
      <Link href={signedIn ? '/scans/new' : '/signup'} className="btn btn-invert mt-8">
        {signedIn ? 'New scan' : 'Create an account'}
        <ArrowUpRight size={18} strokeWidth={1.75} />
      </Link>
    </div>
  );
}
