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

function InYourFiles() {
  const { data: findings, isError, refetch } = useFileFindings(true);
  return (
    <section aria-label="Serious findings in your files" className="panel">
      {isError && !findings ? (
        <LoadFailed what="The findings" retry={refetch} />
      ) : !findings ? (
        <RowsLoading rows={6} what="findings" />
      ) : findings.length ? (
        <ul className="divide-y divide-line">
          {findings.map((finding) => (
            <InFile key={finding.id} finding={finding} />
          ))}
        </ul>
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
    <section aria-label="Known attacks" className="panel">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-3 p-4 md:p-5">
        <label className="relative min-w-0 flex-1 basis-60">
          <Search size={16} strokeWidth={1.75} className="absolute top-1/2 left-3 -translate-y-1/2 text-mute" />
          <input
            type="search"
            defaultValue={q}
            onChange={({ target }) => {
              clearTimeout(timerRef.current);
              timerRef.current = setTimeout(() => change({ q: target.value.trim() }), 300);
            }}
            placeholder="Product or CVE number"
            aria-label="Search by product or CVE number"
            className="control w-full pl-9"
          />
        </label>
        <label className="flex min-h-10 cursor-pointer items-center gap-3">
          <input type="checkbox" role="switch" checked={ransomware} onChange={(event) => change({ ransomware: event.target.checked ? 'true' : '' })} className="switch" />
          Used by ransomware
        </label>
      </div>

      <div className={`border-t border-line transition-opacity ${isPlaceholderData ? 'opacity-60' : ''}`}>
        {isError && !data ? (
          <LoadFailed what="The catalog" retry={refetch} />
        ) : !data ? (
          <RowsLoading rows={8} what="known attacks" />
        ) : data.entries.length ? (
          <ul className="divide-y divide-line">
            {data.entries.map((attack) => (
              <Attack key={attack.id} attack={attack} />
            ))}
          </ul>
        ) : (
          <Blank icon={Search} title="Nothing matches" text="Search for one product at a time, for example Chrome or Exchange." />
        )}
      </div>

      {data && data.total > 0 && (
        <Pager page={page} perPage={ATTACKS_PER_PAGE} total={data.total} what="entry" many="entries" onTurn={(to) => change({ page: to > 1 ? String(to) : '' })} />
      )}
      {data && (
        <p className="border-t border-line px-5 py-3 text-sm text-mute">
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

function Attack({ attack }: { attack: KnownAttack }) {
  return (
    <li>
      <details className="group">
        <summary className="grid list-none gap-x-5 px-5 py-4 hover:bg-soft sm:grid-cols-[minmax(0,1fr)_auto] [&::-webkit-details-marker]:hidden">
          <span className="min-w-0">
            <span className="block font-medium text-ink group-open:text-accent">{attack.title}</span>
            <span className="block text-sm text-mute">
              {attack.product} · {attack.id}
              {attack.ransomware && <span className="font-medium text-danger"> · Used by ransomware</span>}
            </span>
          </span>
          <span className="text-mute max-sm:text-sm">Added {dayDate(attack.added)}</span>
        </summary>
        <div className="max-w-[76ch] space-y-3 px-5 pb-5">
          {attack.description && <p>{attack.description}</p>}
          {attack.action && (
            <p>
              <span className="font-medium text-ink">What to do: </span>
              {attack.action}
            </p>
          )}
          <a href={attack.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-medium text-accent">
            Details in the US vulnerability database
            <ArrowUpRight size={16} strokeWidth={1.75} />
          </a>
        </div>
      </details>
    </li>
  );
}
