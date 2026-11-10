'use client';

import { useEffect, useRef, useState } from 'react';
import { Search } from 'lucide-react';
import { searchDocs } from '../search';
import { PAGE_INDEX } from './parts';

export default function PageSearch() {
  const [query, setQuery] = useState('');
  const [active, setActive] = useState(0);
  const [open, setOpen] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const results = searchDocs(PAGE_INDEX, query);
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

  const go = (href: string) => {
    setQuery('');
    setOpen(false);
    inputRef.current?.blur();
    window.location.hash = href;
  };
  const onKeyDown = (event: React.KeyboardEvent) => {
    if (event.key === 'Escape') {
      event.stopPropagation();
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
    <div className="relative z-20 w-full sm:w-72" onBlur={(e) => !e.currentTarget.contains(e.relatedTarget) && setOpen(false)}>
      <Search size={18} strokeWidth={1.75} className="absolute top-3.5 left-3.5 text-mute" />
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
        className="h-[46px] w-full rounded-[10px] border border-line bg-surface pr-10 pl-10 text-base text-ink placeholder:text-mute [&::-webkit-search-cancel-button]:hidden"
      />
      <kbd className="pointer-events-none absolute top-3 right-3 hidden size-[22px] place-items-center rounded-md border border-line font-sans text-xs text-mute lg:grid">/</kbd>
      {showing && (
        <div id="docs-results" role="listbox" aria-label="Results" className="panel appear absolute top-[54px] right-0 left-0 p-2 lg:left-auto lg:w-96">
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
  );
}
