'use client';

import Link from 'next/link';
import { Bell as BellIcon } from 'lucide-react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { apiGet, apiPut } from '@/lib/api';
import { shortDate } from '@/lib/format';
import Menu from './Menu';
import { usePerson } from './Session';

interface Item {
  id: string;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
  metadata?: { scan_id?: string };
}

export default function Bell() {
  const client = useQueryClient();
  const person = usePerson();
  const { data: unread } = useQuery({
    queryKey: ['notifications', 'unread'],
    queryFn: () => apiGet<{ count: number }>('/notifications/unread-count'),
    refetchInterval: 60_000,
    enabled: !!person,
  });
  const count = unread?.count ?? 0;

  const markRead = async (path: string) => {
    await apiPut(path, {}).catch(() => {});
    client.invalidateQueries({ queryKey: ['notifications'] });
  };

  return (
    <Menu
      label={count ? `Notifications, ${count} unread` : 'Notifications'}
      onOpen={() => client.invalidateQueries({ queryKey: ['notifications'] })}
      className="w-[min(380px,calc(100vw-32px))] max-sm:fixed max-sm:inset-x-4 max-sm:top-20 max-sm:w-auto"
      button={
        <span className="relative">
          <BellIcon size={18} strokeWidth={1.75} />
          {count > 0 && <span className="absolute -top-0.5 -right-0.5 size-2 rounded-full bg-accent ring-2 ring-surface" />}
        </span>
      }
    >
      {(close) => (
        <>
          <div className="flex min-h-10 items-center justify-between gap-4 pl-3">
            <h2 className="font-medium">Notifications</h2>
            {count > 0 && (
              <button type="button" onClick={() => markRead('/notifications/read-all')} className="choice text-accent">
                Mark all read
              </button>
            )}
          </div>
          <Items onOpen={(id) => { markRead(`/notifications/${id}/read`); close(); }} />
        </>
      )}
    </Menu>
  );
}

function Items({ onOpen }: { onOpen: (id: string) => void }) {
  const { data, isError } = useQuery({
    queryKey: ['notifications', 'latest'],
    queryFn: () => apiGet<{ notifications: Item[] }>('/notifications?per_page=8'),
  });
  if (isError) return <p className="px-3 py-4">The notifications did not load. Try again in a moment.</p>;
  if (!data) return <div className="waiting m-3 h-24 rounded-[10px]" />;
  if (!data.notifications.length) return <p className="px-3 py-4">Nothing yet. Finished scans show up here.</p>;
  return (
    <ul className="max-h-[min(440px,60vh)] overflow-y-auto">
      {data.notifications.map(({ id, title, message, is_read, created_at, metadata }) => (
        <li key={id}>
          <Link
            href={metadata?.scan_id ? `/scans/${metadata.scan_id}` : '/scans'}
            onClick={() => onOpen(id)}
            className="grid grid-cols-[8px_1fr_auto] gap-x-3 rounded-[10px] px-3 py-2.5 hover:bg-tint"
          >
            <span className={`mt-2 size-2 rounded-full ${is_read ? '' : 'bg-accent'}`} />
            <span className="min-w-0">
              <span className="block truncate font-medium text-ink">{title}</span>
              <span className="line-clamp-2 text-sm">{message}</span>
            </span>
            <span className="text-sm text-mute">
              {!is_read && <span className="sr-only">Unread, </span>}
              {shortDate(created_at)}
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}
