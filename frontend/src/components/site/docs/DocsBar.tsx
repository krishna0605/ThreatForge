'use client';

import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import { Search } from 'lucide-react';
import type { SearchEntry } from './topics';

interface Props {
  topics: { slug: string; title: string }[];
  index: SearchEntry[];
}

/** Title matches first, then matches in the text. */
export function searchDocs(index: SearchEntry[], query: string) {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  return index
    .map((entry) => {
      const title = `${entry.topic} ${entry.section}`.toLowerCase();
      const found = words.every((word) => title.includes(word) || entry.text.includes(word));
      return { entry, rank: found ? words.filter((word) => title.includes(word)).length + 1 : 0 };
    })
    .filter(({ rank }) => rank > 0)
    .sort((a, b) => b.rank - a.rank)
    .slice(0, 7)
    .map(({ entry }) => entry);
}

export default function DocsBar({ topics, index }: Props) {
  const pathname = usePathname();
  const router = useRouter();
  const [query, setQuery] = useState('');
  const [active, setActive] = useState(0);
  const [open, setOpen] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const currentRef = useRef<HTMLAnchorElement>(null);
  const results = searchDocs(index, query);
  const current = pathname.split('/')[2] ?? 'overview';
  const showing = open && query.trim() !== '';

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const typing = (event.target as HTMLElement).closest('input, textarea, [contenteditable]');
      if (event.key === '/' && !typing) {
        event.preventDefault();
        inputRef.current?.focus();
      }
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, []);

  // On phones the topics scroll sideways; keep the current one in view.
  useEffect(() => {
    const link = currentRef.current;
    if (link?.parentElement?.parentElement) {
      link.parentElement.parentElement.scrollLeft = link.offsetLeft - 24;
    }
  }, [current]);

  const go = (href: string) => {
    setQuery('');
    setOpen(false);
    inputRef.current?.blur();
    router.push(href);
  };

  const onKeyDown = (event: React.KeyboardEvent) => {
    if (event.key === 'Escape') {
      setQuery('');
      setOpen(false);
    } else if (event.key === 'Enter' && results[active]) {
      event.preventDefault();
      go(results[active].href);
    } else if ((event.key === 'ArrowDown' || event.key === 'ArrowUp') && results.length) {
      event.preventDefault();
      setActive((active + (event.key === 'ArrowDown' ? 1 : -1) + results.length) % results.length);
    }
  };

  return (
    <div className="wrap flex flex-col gap-3 pt-10 lg:flex-row lg:items-center lg:justify-between lg:pt-14">
      <nav aria-label="Documentation" className="min-w-0">
        <ul className="relative -mx-5 flex gap-1 overflow-x-auto px-5 [scrollbar-width:none] lg:mx-0 lg:flex-wrap lg:px-0">
          {topics.map(({ slug, title }) => (
            <li key={slug} className="shrink-0">
              <Link
                ref={slug === current ? currentRef : undefined}
                href={slug === 'overview' ? '/documentation' : `/documentation/${slug}`}
                aria-current={slug === current ? 'page' : undefined}
                className="flex h-10 items-center rounded-[10px] px-3.5 text-[0.9375rem] hover:text-accent aria-[current]:bg-tint aria-[current]:font-medium aria-[current]:text-accent"
              >
                {title}
              </Link>
            </li>
          ))}
        </ul>
      </nav>

      <div className="relative shrink-0 lg:w-60" onBlur={(e) => !e.currentTarget.contains(e.relatedTarget) && setOpen(false)}>
        <Search size={18} strokeWidth={1.75} className="absolute top-3 left-3.5 text-mute" />
        <input
          ref={inputRef}
          type="search"
          role="combobox"
          aria-label="Search the documentation"
          aria-expanded={showing}
          aria-controls="docs-results"
          aria-activedescendant={showing && results[active] ? `docs-result-${active}` : undefined}
          placeholder="Search"
          value={query}
          onFocus={() => setOpen(true)}
          onChange={(event) => {
            setQuery(event.target.value);
            setActive(0);
            setOpen(true);
          }}
          onKeyDown={onKeyDown}
          className="h-[42px] w-full rounded-[10px] border border-line bg-surface pr-10 pl-10 text-base text-ink placeholder:text-mute [&::-webkit-search-cancel-button]:hidden"
        />
        <kbd className="pointer-events-none absolute top-2.5 right-2.5 hidden size-[22px] place-items-center rounded-md border border-line font-sans text-xs text-mute lg:grid">
          /
        </kbd>
        {showing && (
          <div id="docs-results" role="listbox" aria-label="Results" className="panel appear absolute top-[50px] right-0 left-0 z-20 p-2 lg:left-auto lg:w-96">
            {results.map((entry, i) => (
              <button
                key={entry.href}
                id={`docs-result-${i}`}
                type="button"
                role="option"
                aria-selected={i === active}
                tabIndex={-1}
                onPointerMove={() => setActive(i)}
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => go(entry.href)}
                className="block w-full rounded-[10px] px-3 py-2 text-left aria-selected:bg-tint"
              >
                <span className="block font-medium text-ink">{entry.section || entry.topic}</span>
                {entry.section && <span className="block text-sm text-mute">{entry.topic}</span>}
              </button>
            ))}
            {!results.length && <p className="px-3 py-2 text-mute">Nothing found. Try a shorter word.</p>}
          </div>
        )}
      </div>
    </div>
  );
}
