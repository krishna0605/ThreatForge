'use client';

import Link from 'next/link';
import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import { ArrowUpRight, ChevronDown, Globe, Search, ShieldCheck } from 'lucide-react';
import { SeverityTag } from '@/components/result/Findings';
import { kindByName } from '@/lib/fileKind';
import { dayDate, fullDate, shortDate } from '@/lib/format';
import { ATTACKS_PER_PAGE, useAttacks, useFileFindings, type FileFinding, type KnownAttack } from '@/lib/threats';
import Pager from './Pager';
import { FileIcon, RowsLoading } from './ScanRows';
import { Blank, LoadFailed, PageTitle } from './States';

export default function ThreatFeed() {
  const attacks = useSearchParams().get('show') === 'attacks';
  return (
    <>
      <PageTitle title="Threat feed" note="Serious findings in your files, and software that attackers target right now">
        <Link href="/threats/map" className="btn btn-quiet btn-small">
          <Globe size={18} strokeWidth={1.75} />
          Threat map
        </Link>
      </PageTitle>
      <nav aria-label="Threat feed" className="mb-4 flex flex-wrap gap-1">
        <Link href="/threats/feed" aria-current={attacks ? undefined : 'page'} className="choice">
          In your files
        </Link>
        <Link href="/threats/feed?show=attacks" aria-current={attacks ? 'page' : undefined} className="choice">
          Known attacks
        </Link>
      </nav>
      {attacks ? <Attacks /> : <InYourFiles />}
    </>
  );
}

const LEVELS = [
  ['', 'All levels'],
  ['critical', 'Critical'],
  ['high', 'High'],
  ['medium', 'Medium'],
];
const FINDING_COLUMNS = 'grid items-center gap-x-4 px-1.5 max-sm:px-0 grid-cols-[minmax(0,1fr)_auto] md:grid-cols-[minmax(0,1fr)_104px_112px]';

function InYourFiles() {
  const { data: findings, isError, refetch } = useFileFindings(true);
  const [text, setText] = useState('');
  const [level, setLevel] = useState('');
  const words = text.toLowerCase().split(/\s+/).filter(Boolean);
  const shown = findings?.filter((finding) => {
    const about = `${finding.title} ${finding.filename ?? ''}`.toLowerCase();
    return (!level || finding.severity === level) && words.every((word) => about.includes(word));
  });

  return (
    <section aria-label="Serious findings in your files" className="panel sheet">
      {!!findings?.length && (
        <div className="flex flex-wrap gap-2 pb-4">
          <SearchField label="Search by file or finding" placeholder="File or finding" value={text} onChange={(event) => setText(event.target.value)} />
          <select aria-label="Severity" value={level} onChange={(event) => setLevel(event.target.value)} className="control">
            {LEVELS.map(([key, name]) => (
              <option key={key} value={key}>
                {name}
              </option>
            ))}
          </select>
        </div>
      )}
      {isError && !findings ? (
        <LoadFailed what="The findings" retry={refetch} />
      ) : !shown ? (
        <RowsLoading rows={6} what="findings" />
      ) : shown.length ? (
        <>
          <div aria-hidden className={`border-b border-line pb-3 text-[0.8125rem] text-mute max-md:hidden ${FINDING_COLUMNS}`}>
            <span>Finding</span>
            <span>Severity</span>
            <span>Found</span>
          </div>
          <ul className="divide-y divide-line">
            {shown.map((finding) => (
              <InFile key={finding.id} finding={finding} />
            ))}
          </ul>
        </>
      ) : findings?.length ? (
        <Blank icon={Search} title="Nothing matches" text="Try another word, or show all levels." />
      ) : (
        <Blank icon={ShieldCheck} title="Nothing serious found" text="When a scan finds something of medium severity or higher, it shows up here.">
          <Link href="/scans/new" className="btn btn-main btn-small">
            Scan a file
          </Link>
        </Blank>
      )}
    </section>
  );
}

function InFile({ finding }: { finding: FileFinding }) {
  const name = finding.filename ?? 'Unnamed file';
  return (
    <li className={`relative py-3.5 hover:bg-tint/60 ${FINDING_COLUMNS}`}>
      <div className="flex min-w-0 items-center gap-3.5">
        <FileIcon kind={kindByName(name)} />
        <div className="min-w-0">
          <Link href={`/scans/${finding.scan_id}`} className="line-clamp-2 font-medium text-ink [overflow-wrap:anywhere] after:absolute after:inset-0">
            {finding.title}
          </Link>
          <p className="truncate text-[0.8125rem] leading-5 text-mute">{name}</p>
        </div>
      </div>
      <div className="flex flex-col max-md:items-end max-md:gap-0.5">
        <span>
          <SeverityTag severity={finding.severity} />
        </span>
        <span className="text-[0.8125rem] leading-5 text-mute md:hidden">{shortDate(finding.detected_at)}</span>
      </div>
      <time dateTime={finding.detected_at} title={fullDate(finding.detected_at)} className="max-md:hidden">
        {shortDate(finding.detected_at)}
      </time>
    </li>
  );
}

function SearchField({ label, ...input }: React.ComponentProps<'input'> & { label: string }) {
  return (
    <label className="relative mr-auto min-w-0 flex-1 basis-60 sm:max-w-[360px]">
      <Search size={16} strokeWidth={1.75} className="absolute top-1/2 left-3 -translate-y-1/2 text-mute" />
      <input {...input} type="search" aria-label={label} className="control w-full pl-9" />
    </label>
  );
}

function Attacks() {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const timerRef = useRef<ReturnType<typeof setTimeout>>(undefined);
  const q = params.get('q') ?? '';
  const ransomware = params.get('ransomware') === 'true';
  const page = Math.max(1, Number(params.get('page')) || 1);
  const { data, isError, isPlaceholderData, refetch } = useAttacks(q, ransomware, page, true);
  useEffect(() => () => clearTimeout(timerRef.current), []);

  const change = (changes: Record<string, string>) => {
    const next = new URLSearchParams(window.location.search);
    next.delete('page');
    Object.entries(changes).forEach(([key, value]) => (value ? next.set(key, value) : next.delete(key)));
    router.replace(`${pathname}?${next}`, { scroll: false });
  };

  return (
    <section aria-label="Known attacks" className="panel sheet">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-3 pb-4">
        <SearchField
          label="Search by product or CVE number"
          placeholder="Product or CVE number"
          defaultValue={q}
          onChange={({ target }) => {
            clearTimeout(timerRef.current);
            timerRef.current = setTimeout(() => change({ q: target.value.trim() }), 300);
          }}
        />
        <label className="flex min-h-10 cursor-pointer items-center gap-3">
          <input type="checkbox" role="switch" checked={ransomware} onChange={(event) => change({ ransomware: event.target.checked ? 'true' : '' })} className="switch" />
          Used by ransomware
        </label>
      </div>

      <div className={`transition-opacity ${isPlaceholderData ? 'opacity-60' : ''}`}>
        {isError && !data ? (
          <LoadFailed what="The catalog" retry={refetch} />
        ) : !data ? (
          <RowsLoading rows={8} what="known attacks" />
        ) : data.entries.length ? (
          <>
            <div aria-hidden className={`border-b border-line pb-3 text-[0.8125rem] text-mute max-md:hidden ${ATTACK_COLUMNS}`}>
              <span>Weakness</span>
              <span />
              <span>Added</span>
            </div>
            <ul className="divide-y divide-line">
              {data.entries.map((attack) => (
                <Attack key={attack.id} attack={attack} />
              ))}
            </ul>
          </>
        ) : (
          <Blank icon={Search} title="Nothing matches" text="Search for one product at a time, for example Chrome or Exchange." />
        )}
      </div>

      {data && data.total > 0 && (
        <Pager page={page} perPage={ATTACKS_PER_PAGE} total={data.total} what="entry" many="entries" onTurn={(to) => change({ page: to > 1 ? String(to) : '' })} />
      )}
      {data && (
        <p className="border-t border-line px-1.5 py-3 text-[0.8125rem] text-mute">
          Source:{' '}
          <a href={data.source.url} target="_blank" rel="noreferrer" className="text-accent underline underline-offset-4">
            {data.source.name}
          </a>
          {data.published && `, updated ${dayDate(data.published)}`}
        </p>
      )}
    </section>
  );
}

const ATTACK_COLUMNS = 'grid items-center gap-x-4 px-1.5 max-sm:px-0 grid-cols-[minmax(0,1fr)_auto] md:grid-cols-[minmax(0,1fr)_120px_136px]';

function Attack({ attack }: { attack: KnownAttack }) {
  return (
    <li>
      <details className="group">
        <summary className={`list-none py-3.5 hover:bg-tint/60 [&::-webkit-details-marker]:hidden ${ATTACK_COLUMNS}`}>
          <span className="min-w-0">
            <span className="block font-medium text-ink group-open:text-accent">{attack.title}</span>
            <span className="block text-[0.8125rem] leading-5 text-mute">
              {attack.product} · {attack.id}
            </span>
          </span>
          <span className="max-md:col-start-1 max-md:row-start-2">
            {attack.ransomware && <span className="inline-block rounded-md bg-danger-soft px-2 py-0.5 text-sm font-medium text-danger max-md:mt-1.5">Ransomware</span>}
          </span>
          <span className="flex items-center justify-between gap-3 max-md:col-start-2 max-md:row-span-2 max-md:row-start-1">
            <span className="max-sm:hidden">{dayDate(attack.added)}</span>
            <ChevronDown size={18} strokeWidth={1.75} className="shrink-0 text-mute transition-transform group-open:rotate-180" />
          </span>
        </summary>
        <div className="max-w-[76ch] space-y-3 px-1.5 pt-1 pb-5 max-sm:px-0">
          <p className="text-[0.8125rem] text-mute sm:hidden">Added {dayDate(attack.added)}</p>
          {attack.description && <p>{attack.description}</p>}
          {attack.action && (
            <p>
              <span className="font-medium text-ink">What to do: </span>
              {attack.action}
            </p>
          )}
          <a href={attack.url} target="_blank" rel="noreferrer" className="link">
            Details in the US vulnerability database
            <ArrowUpRight size={16} strokeWidth={1.75} />
          </a>
        </div>
      </details>
    </li>
  );
}
