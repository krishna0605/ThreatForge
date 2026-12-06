'use client';

import Link from 'next/link';
import { History } from 'lucide-react';
import { useInfiniteQuery } from '@tanstack/react-query';
import { getActivity, type ActivityEntry } from '@/lib/account';
import { fullDate, plural, shortDate } from '@/lib/format';
import { RowsLoading } from '../ScanRows';
import { Blank, LoadFailed } from '../States';
import { Part } from './Pieces';

const SAYS: Record<string, (details: Record<string, unknown>) => string> = {
  login: () => 'Signed in',
  login_mfa: () => 'Signed in with the second step',
  login_google: () => 'Signed in with Google',
  signup: () => 'Account created',
  logout: () => 'Signed out',
  login_refused: () => 'Sign-in refused, the address is not on your list',
  mfa_enabled: () => 'Second step turned on',
  mfa_disabled: () => 'Second step turned off',
  mfa_verification_unavailable: () => 'Second step could not be checked',
  password_changed: () => 'Password changed',
  session_ended: ({ browser, os }) => `Signed out ${browser ?? 'a browser'} on ${os ?? 'another device'}`,
  sessions_ended: ({ signed_out }) => `Signed out ${plural(Number(signed_out) || 0, 'other device')}`,
  preferences_changed: () => 'Security settings changed',
  network_allowed: ({ network }) => `Allowed address added: ${network}`,
  network_removed: ({ network }) => `Allowed address removed: ${network}`,
  api_key_created: ({ label }) => `API key created: ${label}`,
  api_key_deleted: ({ label }) => `API key deleted: ${label}`,
  rule_created: ({ name }) => `Rule created: ${name}`,
  rule_deleted: ({ name }) => `Rule deleted: ${name}`,
  scan_queued: ({ filename }) => `File uploaded: ${filename ?? 'unnamed'}`,
  scan_completed: ({ filename }) => `Scan finished: ${filename ?? 'unnamed file'}`,
};

/** An entry in words. An unknown one still shows its name. */
export function describe({ action, details }: Pick<ActivityEntry, 'action' | 'details'>) {
  const known = SAYS[action]?.(details);
  const words = action.replaceAll('_', ' ');
  return known ?? words.charAt(0).toUpperCase() + words.slice(1);
}

export default function Activity() {
  const { data, isError, refetch, hasNextPage, fetchNextPage, isFetchingNextPage } = useInfiniteQuery({
    queryKey: ['activity'],
    queryFn: ({ pageParam }) => getActivity(pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: ({ next }) => next,
    staleTime: 0,
  });
  const entries = data?.pages.flatMap((page) => page.entries);

  if (isError && !entries) return <LoadFailed what="The activity" retry={refetch} />;
  if (!entries) return <RowsLoading rows={8} what="activity" />;
  if (!entries.length) return <Blank icon={History} title="Nothing yet" text="Sign-ins, changed settings and scans show up here." />;
  return (
    <Part
      title="Activity"
      note="Everything that happened in your account. If you do not recognize a sign-in, change your password."
      action={
        <Link href="/settings/security" className="btn btn-quiet btn-small">
          Back to security
        </Link>
      }
    >
      <ul className="divide-y divide-line">
        {entries.map((entry) => (
          <li key={entry.id} className="flex items-baseline justify-between gap-6 py-3">
            <span className="min-w-0">
              <span className="text-ink [overflow-wrap:anywhere]">{describe(entry)}</span>
              {entry.ip_address && <span className="block text-[0.8125rem] leading-5 text-mute">{entry.ip_address}</span>}
            </span>
            <time dateTime={entry.created_at} title={fullDate(entry.created_at)} className="shrink-0 text-mute">
              {shortDate(entry.created_at)}
            </time>
          </li>
        ))}
      </ul>
      {hasNextPage && (
        <div className="py-4 text-center">
          <button type="button" onClick={() => !isFetchingNextPage && fetchNextPage()} aria-disabled={isFetchingNextPage} className="btn btn-quiet btn-small">
            Show older
          </button>
        </div>
      )}
    </Part>
  );
}
