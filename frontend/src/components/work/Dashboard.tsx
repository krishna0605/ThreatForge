'use client';

import Link from 'next/link';
import { useState } from 'react';
import { ArrowRight, ArrowUpRight, ChevronDown, Pause, Play, Plus, ScanLine } from 'lucide-react';
import { useArtwork } from '@/components/site/artwork/useArtwork';
import { createWave } from '@/components/site/artwork/wave';
import { plural } from '@/lib/format';
import { useOverview, useScans, type Overview } from '@/lib/scans';
import ScanRows, { RowsLoading } from './ScanRows';
import { usePerson } from './Session';
import { Blank, LoadFailed } from './States';
import { MORE_PAGES } from './places';

export default function Dashboard() {
  return (
    <div className="space-y-5">
      <Welcome />
      <Recent />
      <ul className="grid gap-5 md:grid-cols-3">
        {MORE_PAGES.map(({ href, title, about, icon: Icon }) => (
          <li key={href} className="panel relative flex items-center gap-4 p-5 hover:border-accent">
            <Icon size={22} strokeWidth={1.5} className="shrink-0 text-accent" />
            <div className="min-w-0 flex-1">
              <h2 className="font-medium">
                <Link href={href} className="after:absolute after:inset-0">
                  {title}
                </Link>
              </h2>
              <p className="text-sm">{about}</p>
            </div>
            <ArrowUpRight size={18} strokeWidth={1.75} className="shrink-0 text-mute" />
          </li>
        ))}
      </ul>
      <Workspace />
    </div>
  );
}

function Welcome() {
  const person = usePerson();
  const { data } = useOverview();
  const { canvasRef, paused, ready, togglePaused } = useArtwork(createWave);
  const waiting = data?.counts.to_review ?? 0;
  const first = (person?.display_name || person?.email || '').split(/[\s@]/)[0];
  const note = !data
    ? ''
    : waiting
      ? `${waiting === 1 ? 'One scan is' : `${waiting} scans are`} waiting for your review`
      : data.counts.total
        ? 'You have reviewed everything'
        : 'Upload a file to get your first result';

  return (
    <section className="panel relative overflow-hidden px-6 py-8 max-sm:pb-32 sm:px-10 sm:py-10">
      <canvas
        ref={canvasRef}
        aria-hidden
        className={`pointer-events-none absolute transition-opacity duration-500 max-sm:inset-x-0 max-sm:-bottom-3 max-sm:h-36 max-sm:w-full sm:top-[-8%] sm:right-[-3%] sm:h-[116%] sm:w-[62%] sm:[mask-image:linear-gradient(to_right,transparent_2%,black_46%)] ${ready ? 'opacity-90' : 'opacity-0'}`}
      />
      <div className="relative">
        <h1 className="title text-[clamp(1.875rem,1.4rem+1.9vw,2.75rem)]">
          Welcome back, <em>{first}</em>
        </h1>
        <p className="mt-2 min-h-7 text-base">{note}</p>
        <div className="mt-6 flex flex-wrap gap-3">
          <Link href="/scans/new" className="btn btn-main btn-small">
            <Plus size={18} strokeWidth={1.75} />
            New scan
          </Link>
          <Link href={waiting ? '/scans?show=to_review' : '/reports'} className="btn btn-quiet btn-small">
            {waiting ? 'Review now' : 'View reports'}
          </Link>
        </div>
      </div>
      <button type="button" onClick={togglePaused} aria-label={paused ? 'Play animation' : 'Pause animation'} className="round absolute right-4 bottom-4">
        {paused ? <Play size={14} strokeWidth={1.75} /> : <Pause size={14} strokeWidth={1.75} />}
      </button>
    </section>
  );
}

const VIEWS = [
  ['all', 'All scans'],
  ['to_review', 'Needs review'],
  ['clean', 'Clean'],
];

function Recent() {
  const [show, setShow] = useState('all');
  const { data, isError, isPlaceholderData, refetch } = useScans({ show, per_page: 5 });
  return (
    <section aria-labelledby="recent" className="panel pt-5">
      <div className="mb-4 flex flex-wrap items-center gap-x-5 gap-y-3 px-5">
        <h2 id="recent" className="heading">
          Recent scans
        </h2>
        <div role="group" aria-label="Show" className="order-1 flex gap-1 max-sm:-mx-2 max-sm:w-full sm:order-none">
          {VIEWS.map(([key, label]) => (
            <button key={key} type="button" aria-pressed={show === key} onClick={() => setShow(key)} className="choice">
              {label}
            </button>
          ))}
        </div>
        <Link href={show === 'all' ? '/scans' : `/scans?show=${show}`} className="link ml-auto">
          View all
          <ArrowRight size={16} strokeWidth={1.75} />
        </Link>
      </div>
      <div className={`pb-2 transition-opacity ${isPlaceholderData ? 'opacity-60' : ''}`}>
        {isError && !data ? (
          <LoadFailed what="Your scans" retry={refetch} />
        ) : !data ? (
          <RowsLoading />
        ) : data.scans.length ? (
          <ScanRows scans={data.scans} />
        ) : show === 'all' ? (
          <Blank icon={ScanLine} title="No scans yet" text="Programs, documents, images and network captures all work.">
            <Link href="/scans/new" className="btn btn-main btn-small">
              Scan a file
            </Link>
          </Blank>
        ) : (
          <p className="px-5 py-12 text-center">{show === 'clean' ? 'No clean files yet' : 'Nothing is waiting for you'}</p>
        )}
      </div>
    </section>
  );
}

const FOUND_BY: Record<string, string> = {
  malware: 'Malware model',
  yara: 'Detection rules',
  entropy: 'Randomness',
  pe_header: 'Program structure',
  steganography: 'Hidden data',
  network: 'Network traffic',
  strings: 'Text inside the file',
};

function Workspace() {
  const { data } = useOverview();
  return (
    <details className="group panel">
      <summary className="flex list-none items-center justify-between gap-4 rounded-2xl px-5 py-4 [&::-webkit-details-marker]:hidden">
        <h2 className="heading">Workspace overview</h2>
        <ChevronDown size={18} strokeWidth={1.75} className="text-mute transition-transform group-open:rotate-180" />
      </summary>
      {data ? <Numbers data={data} /> : <div className="waiting mx-5 mb-5 h-40 rounded-xl" />}
    </details>
  );
}

function Numbers({ data: { counts, activity, found } }: { data: Overview }) {
  const sources = Object.entries(found).sort(([, a], [, b]) => b - a);
  const most = Math.max(1, ...activity.map(({ scans }) => scans));
  const week = activity.reduce((sum, { scans }) => sum + scans, 0);
  const results = [
    ['Scans', counts.total, ''],
    ['Clean', counts.clean, 'clean'],
    ['Suspicious', counts.suspicious, 'suspicious'],
    ['Malicious', counts.malicious, 'malicious'],
    ['Incomplete', counts.incomplete, 'incomplete'],
  ] as const;

  return (
    <div className="border-t border-line px-5 pt-5 pb-6">
      <dl className="grid grid-cols-2 gap-x-6 gap-y-5 sm:grid-cols-5">
        {results.map(([label, count, show]) => (
          <div key={label} className="flex flex-col">
            <dt className="order-1 text-mute">{label}</dt>
            <dd className="text-[1.75rem] leading-9 font-[560] tracking-[-0.03em] tabular-nums">
              <Link href={show ? `/scans?show=${show}` : '/scans'} className="text-ink hover:text-accent">
                {count.toLocaleString()}
              </Link>
            </dd>
          </div>
        ))}
      </dl>
      <div className="mt-8 grid gap-x-12 gap-y-8 md:grid-cols-2">
        <section>
          <h3 className="font-medium">Last 7 days</h3>
          <p className="text-mute">{plural(week, 'scan')}, the solid blue part needed a closer look</p>
          <ol className="mt-4 grid grid-cols-7 gap-2">
            {activity.map(({ date, scans, flagged }) => {
              const day = new Date(`${date}T12:00`);
              return (
                <li key={date} title={`${plural(scans, 'scan')}, ${flagged} flagged`} className="flex flex-col items-center gap-1.5 text-sm">
                  <span className="text-ink tabular-nums">{scans}</span>
                  <span aria-hidden className="flex h-16 w-full max-w-8 flex-col justify-end">
                    <span className="flex min-h-0.5 flex-col justify-end overflow-hidden rounded-t bg-accent/30" style={{ height: `${(scans / most) * 100}%` }}>
                      {flagged > 0 && <span className="bg-accent" style={{ height: `${(flagged / scans) * 100}%` }} />}
                    </span>
                  </span>
                  <span className="sr-only">{flagged} needed a closer look</span>
                  <time dateTime={date} className="text-mute">
                    {day.toLocaleDateString(undefined, { weekday: 'short' })}
                  </time>
                </li>
              );
            })}
          </ol>
        </section>
        <section>
          <h3 className="font-medium">What raised concern</h3>
          <p className="text-mute">Findings of medium severity or higher, by check</p>
          {sources.length ? (
            <ul className="mt-3 divide-y divide-line">
              {sources.map(([type, count]) => (
                <li key={type} className="flex justify-between gap-4 py-2">
                  <span>{FOUND_BY[type] ?? type}</span>
                  <span className="text-ink tabular-nums">{count}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-4">No check has raised concern so far.</p>
          )}
        </section>
      </div>
    </div>
  );
}
