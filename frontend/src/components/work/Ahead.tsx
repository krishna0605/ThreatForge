'use client';

import { useEffect } from 'react';
import { useQueryClient, type QueryClient } from '@tanstack/react-query';
import { meQuery } from '@/lib/account';
import { ruleQuery, rulesQuery } from '@/lib/rules';
import { filterOf, overviewQuery, scanQuery, scansQuery } from '@/lib/scans';
import { findingsQuery, placesQuery } from '@/lib/threats';

/** A pointer that only crosses a link does not stay this long. */
const RESTS_MS = 65;
const ONE = /^\/(scans|reports|rules)\/([0-9a-f-]{36})$/;

/** Loads what the page behind a link shows first. Data that is still fresh is not asked for again. */
function load(client: QueryClient, { pathname, searchParams }: URL) {
  const [, kind, id] = ONE.exec(pathname) ?? [];
  if (id) return kind === 'rules' ? client.prefetchQuery(ruleQuery(id)) : client.prefetchQuery(scanQuery(id));
  switch (pathname) {
    case '/dashboard':
      client.prefetchQuery(overviewQuery());
      return client.prefetchQuery(scansQuery({ show: 'all', per_page: 5 }));
    case '/scans':
    case '/reports':
      return client.prefetchQuery(scansQuery(filterOf(searchParams), pathname === '/reports'));
    case '/rules':
      return client.prefetchQuery(rulesQuery);
    case '/settings':
      return client.prefetchQuery(meQuery);
    case '/threats/feed':
      return searchParams.size ? undefined : client.prefetchQuery(findingsQuery);
    case '/threats/map':
      return client.prefetchQuery(placesQuery);
  }
}

/** Asks for the data of a page as soon as the pointer rests on its link, or a finger or the keyboard reaches it. */
export default function Ahead() {
  const client = useQueryClient();

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    const reach = (event: Event) => {
      clearTimeout(timer);
      const link = (event.target as Element).closest?.('a');
      if (!link?.href || link.origin !== window.location.origin || link.href === window.location.href) return;
      if (event.type === 'pointerdown') load(client, new URL(link.href));
      else timer = setTimeout(() => load(client, new URL(link.href)), RESTS_MS);
    };
    const events = ['pointerover', 'pointerdown', 'focusin'];
    events.forEach((name) => document.addEventListener(name, reach, { passive: true }));
    return () => {
      clearTimeout(timer);
      events.forEach((name) => document.removeEventListener(name, reach));
    };
  }, [client]);
  return null;
}
