'use client';

import dynamic from 'next/dynamic';
import Link from 'next/link';
import { useState } from 'react';
import { Activity, ArrowRight, ArrowUpRight, ChevronDown, Eye, FileText, Plus, ScanLine } from 'lucide-react';
import { VerdictTag } from '@/components/result/Verdict';
import { useArtwork } from '@/components/site/artwork/useArtwork';
import { createWave } from '@/components/site/artwork/wave';
import { KIND_LABELS, kindByName } from '@/lib/fileKind';
import { fileSize, fullDate, shortDate } from '@/lib/format';
import { useOverview, useScans, type ScanRow } from '@/lib/scans';
import { FileIcon, RowsLoading, stateOf } from './ScanRows';
import { usePerson } from './Session';
import { Blank, LoadFailed } from './States';
import { MORE_PAGES } from './places';

const Numbers = dynamic(() => import('./Numbers'), { loading: () => <div className="waiting mt-5 h-72 rounded-2xl" /> });

export default function Dashboard() {
  return (
    <div className="space-y-6">
      <Welcome />
      <Recent />
      <Shortcuts />
      <Overview />
    </div>
  );
}

function Welcome() {
  const person = usePerson();
  const { data } = useOverview();
  const { canvasRef, ready } = useArtwork(createWave);
  const name = (person?.display_name || person?.email.split('@')[0] || '').trim().split(/\s+/)[0];
  const waiting = data?.counts.to_review ?? 0;
  const note = !data
    ? ''
    : waiting
      ? `${waiting === 1 ? 'One scan is' : `${waiting} scans are`} waiting for your review.`
      : data.counts.total
        ? 'You have reviewed everything.'
        : 'Upload a file to get your first result.';

  return (
    <section className="panel welcome relative overflow-hidden px-[clamp(22px,3.6vw,50px)] py-[clamp(28px,3.8vw,52px)] max-sm:pb-36">
      <canvas
        ref={canvasRef}
        aria-hidden
        className={`pointer-events-none absolute transition-opacity duration-500 dark:brightness-125 max-sm:inset-x-0 max-sm:-bottom-3 max-sm:h-40 max-sm:w-full sm:top-[-7%] sm:right-[-3%] sm:h-[115%] sm:w-[64%] sm:[mask-image:linear-gradient(to_right,transparent_2%,black_48%)] ${ready ? 'opacity-95' : 'opacity-0'}`}
      />
      <div className="relative sm:max-w-[65%]">
        <h1 className="title text-[clamp(2.125rem,1.5rem+2.5vw,3.25rem)] [overflow-wrap:anywhere]">
          Welcome back, <em>{name}</em>
        </h1>
        <p className="mt-2.5 min-h-7 text-base">{note}</p>
        <div className="mt-6 flex flex-wrap gap-3">
          <Link href="/scans/new" className="btn btn-main btn-small">
            <Plus size={18} strokeWidth={1.75} />
            New scan
          </Link>
          {waiting ? (
            <Link href="/scans?show=to_review" className="btn btn-quiet btn-small">
              <Eye size={17} strokeWidth={1.75} />
              Review now
            </Link>
          ) : (
            <Link href="/reports" className="btn btn-quiet btn-small">
              <FileText size={17} strokeWidth={1.75} />
              View reports
            </Link>
          )}
        </div>
      </div>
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
    <section aria-labelledby="recent" className="panel px-[clamp(14px,2.35vw,32px)] pt-[clamp(18px,2.2vw,28px)] pb-2.5">
      <div className="flex items-center justify-between gap-4">
        <h2 id="recent" className="heading">
          Recent scans
        </h2>
        <Link href={show === 'all' ? '/scans' : `/scans?show=${show}`} className="link">
          View all
          <ArrowRight size={16} strokeWidth={1.75} />
        </Link>
      </div>
      <div role="group" aria-label="Show" className="mt-4 mb-4 flex gap-1">
        {VIEWS.map(([key, label]) => (
          <button key={key} type="button" aria-pressed={show === key} onClick={() => setShow(key)} className="choice text-sm">
            {label}
          </button>
        ))}
      </div>
      <div className={`border-t border-line transition-opacity ${isPlaceholderData ? 'opacity-60' : ''}`}>
        {isError && !data ? (
          <LoadFailed what="Your scans" retry={refetch} />
        ) : !data ? (
          <RowsLoading />
        ) : data.scans.length ? (
          <ul className="divide-y divide-line">
            {data.scans.map((scan) => (
              <RecentRow key={scan.id} scan={scan} />
            ))}
          </ul>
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

function RecentRow({ scan }: { scan: ScanRow }) {
  const name = scan.filename ?? 'Unnamed file';
  const kind = kindByName(name);
  return (
    <li className="group relative grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3 px-1.5 py-4 hover:bg-tint/60 max-sm:px-0 md:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_minmax(0,1fr)_minmax(0,1fr)_18px]">
      <div className="flex min-w-0 items-center gap-3.5">
        <FileIcon kind={kind} />
        <div className="min-w-0">
          <Link href={`/scans/${scan.id}`} className="block truncate font-medium text-ink after:absolute after:inset-0">
            {name}
          </Link>
          <span className="block truncate text-[0.8125rem] leading-5 text-mute">
            <span className="max-md:hidden">{KIND_LABELS[kind]} · </span>
            {fileSize(scan.file_size)}
            <span className="md:hidden"> · {shortDate(scan.created_at)}</span>
          </span>
        </div>
      </div>
      <time dateTime={scan.created_at} title={fullDate(scan.created_at)} className="max-md:hidden">
        {shortDate(scan.created_at)}
      </time>
      <div>
        <VerdictTag scan={scan} />
      </div>
      <span className="max-md:hidden">{stateOf(scan)}</span>
      <ArrowRight size={18} strokeWidth={1.75} className="text-mute group-hover:text-accent max-md:hidden" />
    </li>
  );
}

function Shortcuts() {
  return (
    <ul className="grid gap-5 max-md:gap-3 md:grid-cols-3">
      {MORE_PAGES.map(({ href, title, about, icon: Icon }) => (
        <li key={href} className="panel relative flex items-center gap-4 p-6 transition-colors hover:border-accent max-lg:p-5">
          <span className="stamp">
            <Icon size={20} strokeWidth={1.75} />
          </span>
          <div className="min-w-0 flex-1">
            <h2 className="text-[1.0625rem] font-semibold tracking-[-0.03em]">
              <Link href={href} className="after:absolute after:inset-0">
                {title}
              </Link>
            </h2>
            <p className="text-sm leading-5">{about}</p>
          </div>
          <ArrowUpRight size={18} strokeWidth={1.75} className="shrink-0 text-accent" />
        </li>
      ))}
    </ul>
  );
}

function Overview() {
  const { data } = useOverview();
  const [open, setOpen] = useState(false);
  return (
    <details className="group panel" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="flex list-none items-center gap-3 rounded-[24px] px-6 py-5 text-ink max-sm:px-4 [&::-webkit-details-marker]:hidden">
        <Activity size={19} strokeWidth={1.75} className="text-accent" />
        <h2 className="text-base font-medium">Workspace overview</h2>
        <ChevronDown size={18} strokeWidth={1.75} className="ml-auto transition-transform group-open:rotate-180" />
      </summary>
      {open && data && <Numbers data={data} />}
    </details>
  );
}
