'use client';

import { useRouter } from 'next/navigation';
import { useEffect, useId, useRef, useState } from 'react';
import { CornerDownLeft, Search } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { VerdictTag } from '@/components/result/Verdict';
import { kindByName } from '@/lib/fileKind';
import { shortDate } from '@/lib/format';
import { listScans, type ScanRow } from '@/lib/scans';
import { FileIcon } from './ScanRows';
import { ALL_PAGES } from './places';

interface Hit {
  href: string;
  title: string;
  note: string;
  icon?: typeof Search;
  /** Only for files. */
  scan?: ScanRow;
}

export function useLater<T>(value: T, ms = 250) {
  const [later, setLater] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setLater(value), ms);
    return () => clearTimeout(timer);
  }, [value, ms]);
  return later;
}

/** Search for files and pages from anywhere. Opens with Ctrl K, or Cmd K on a Mac. */
export default function Finder() {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key.toLowerCase() !== 'k' || !(event.ctrlKey || event.metaKey)) return;
      event.preventDefault();
      setOpen(true);
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, []);
  useEffect(() => {
    if (open) dialogRef.current?.showModal();
  }, [open]);

  return (
    <>
      <button type="button" onClick={() => setOpen(true)} aria-label="Search" aria-keyshortcuts="Control+K Meta+K" className="tool">
        <Search size={18} strokeWidth={1.75} />
      </button>
      <dialog
        ref={dialogRef}
        aria-label="Search"
        onClose={() => setOpen(false)}
        onClick={(event) => event.target === event.currentTarget && dialogRef.current?.close()}
        className="panel over mt-[12vh] w-[min(600px,calc(100vw-32px))] overflow-hidden"
      >
        {open && <Results close={() => dialogRef.current?.close()} />}
      </dialog>
    </>
  );
}

function Results({ close }: { close: () => void }) {
  const router = useRouter();
  const listId = useId();
  const [text, setText] = useState('');
  const [active, setActive] = useState(0);
  const query = useLater(text.trim());
  const { data, isFetching, isPlaceholderData } = useQuery({
    queryKey: ['scans', 'find', query],
    queryFn: () => listScans({ q: query, per_page: 6 }),
    placeholderData: (previous) => previous,
  });

  const word = text.trim().toLowerCase();
  const fresh = query === text.trim() && !isPlaceholderData;
  const pages: Hit[] = ALL_PAGES.filter(({ title }) => title.toLowerCase().includes(word)).slice(0, word ? 4 : 0);
  // Until the answer for this text is there, only files that surely match stay in the list.
  const found = (data?.scans ?? []).filter(({ filename }) => fresh || filename?.toLowerCase().includes(word));
  const files: Hit[] = found.map((scan) => ({
    href: `/scans/${scan.id}`,
    title: scan.filename ?? 'Unnamed file',
    note: shortDate(scan.created_at),
    scan,
  }));
  // Pages are known at once, so they come first and nothing moves when the files arrive.
  const hits = [...pages, ...files];
  const go = (href: string) => {
    close();
    router.push(href);
  };

  const onKeyDown = (event: React.KeyboardEvent) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (step && hits.length) {
      event.preventDefault();
      setActive((active + step + hits.length) % hits.length);
    }
    if (event.key === 'Enter' && hits[active]) {
      event.preventDefault();
      go(hits[active].href);
    }
  };

  return (
    <>
      <label className="flex items-center gap-3 border-b border-line px-5">
        <Search size={18} strokeWidth={1.75} className="shrink-0 text-mute" />
        <input
          autoFocus
          role="combobox"
          aria-expanded
          aria-controls={listId}
          aria-activedescendant={hits[active] && `${listId}-${active}`}
          aria-label="File name, SHA-256 or page"
          placeholder="File name, SHA-256 or page"
          value={text}
          onChange={(event) => {
            setText(event.target.value);
            setActive(0);
          }}
          onKeyDown={onKeyDown}
          className="h-14 w-full bg-transparent text-base text-ink outline-none placeholder:text-mute"
        />
        <kbd className="rounded-md border border-line px-1.5 text-xs text-mute">Esc</kbd>
      </label>
      <ul id={listId} role="listbox" aria-label="Results" aria-busy={isFetching} className="max-h-[50vh] overflow-y-auto p-2">
        {hits.map(({ href, title, note, icon: Icon, scan }, i) => (
          <li
            key={href}
            id={`${listId}-${i}`}
            role="option"
            aria-selected={i === active}
            onPointerMove={() => setActive(i)}
            onClick={() => go(href)}
            className="flex min-h-13 cursor-pointer items-center gap-3 rounded-xl px-2.5 py-2 text-ink aria-selected:bg-tint aria-selected:text-accent"
          >
            {Icon ? (
              <span className="stamp size-9">
                <Icon size={18} strokeWidth={1.75} />
              </span>
            ) : (
              <FileIcon kind={kindByName(title)} small />
            )}
            <span className="min-w-0 flex-1 truncate">{title}</span>
            {scan && <VerdictTag scan={scan} className="max-sm:hidden" />}
            <span className="shrink-0 text-sm text-mute">{note}</span>
            {i === active && <CornerDownLeft size={16} strokeWidth={1.75} className="shrink-0 max-sm:hidden" />}
          </li>
        ))}
      </ul>
      <p role="status" className={hits.length || isFetching || !fresh ? 'sr-only' : 'px-5 pt-2 pb-6 text-center'}>
        {hits.length ? `${hits.length} results` : `No file or page matches “${query}”`}
      </p>
    </>
  );
}
