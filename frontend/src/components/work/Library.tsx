'use client';

import Link from 'next/link';
import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import { FileDown, FileText, ScanLine, Search, Trash2 } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { plural } from '@/lib/format';
import { deleteScans, getScan, useScans, type ScanRow } from '@/lib/scans';
import { DeleteDialog } from './Dialog';
import { reasonOf, say } from './Notice';
import Pager from './Pager';
import ScanRows, { RowsLoading } from './ScanRows';
import { Blank, LoadFailed, PageTitle } from './States';

const RESULTS = [
  ['all', 'All results'],
  ['to_review', 'Needs review'],
  ['reviewed', 'Reviewed'],
  ['clean', 'Clean'],
  ['suspicious', 'Suspicious'],
  ['malicious', 'Malicious'],
  ['incomplete', 'Incomplete'],
];
const ENDINGS = [
  ['running', 'Running'],
  ['failed', 'Failed'],
];
const PERIODS = [
  ['', 'Any time'],
  ['1', 'Last 24 hours'],
  ['7', 'Last 7 days'],
  ['30', 'Last 30 days'],
  ['90', 'Last 90 days'],
];
const ORDERS = [
  ['newest', 'Newest first'],
  ['oldest', 'Oldest first'],
  ['score', 'Highest score'],
];
const PER_PAGE = 15;

/** The list of all scans, or of all finished reports. Its filters live in the address. */
export default function Library({ reports = false }: { reports?: boolean }) {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const client = useQueryClient();
  const searchRef = useRef<HTMLInputElement>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout>>(undefined);
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);

  const q = params.get('q') ?? '';
  const show = params.get('show') ?? 'all';
  const days = params.get('days') ?? '';
  const sort = params.get('sort') ?? 'newest';
  const page = Math.max(1, Number(params.get('page')) || 1);
  const filtered = !!q || show !== 'all' || !!days;

  const { data, isError, isPlaceholderData, refetch } = useScans({ q, show, days, sort, page, per_page: PER_PAGE }, reports);
  const scans = data?.scans ?? [];
  const chosen = scans.filter(({ id }) => picked.has(id));

  // The address can change without typing, for example with the back button.
  useEffect(() => {
    if (searchRef.current && document.activeElement !== searchRef.current) searchRef.current.value = q;
  }, [q]);
  useEffect(() => () => clearTimeout(timerRef.current), []);

  const change = (changes: Record<string, string>) => {
    const next = new URLSearchParams(window.location.search);
    next.delete('page');
    Object.entries(changes).forEach(([key, value]) => (value ? next.set(key, value) : next.delete(key)));
    const query = next.toString();
    router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
  };
  const search = (text: string) => {
    clearTimeout(timerRef.current);
    timerRef.current = setTimeout(() => change({ q: text.trim() }), 300);
  };
  const clear = () => {
    if (searchRef.current) searchRef.current.value = '';
    router.replace(pathname, { scroll: false });
  };
  const choose = (id: string) =>
    setPicked((before) => {
      const next = new Set(before);
      if (!next.delete(id)) next.add(id);
      return next;
    });

  const remove = async () => {
    if (busy) return;
    setBusy(true);
    try {
      const { deleted } = await deleteScans(chosen.map(({ id }) => id));
      say(`${plural(deleted, 'scan')} deleted`);
      setPicked(new Set());
      setAsking(false);
      if (deleted === scans.length && page > 1) change({ page: String(page - 1) });
      client.invalidateQueries({ queryKey: ['scans'] });
      client.invalidateQueries({ queryKey: ['overview'] });
    } catch (error) {
      say(reasonOf(error, 'The scans were not deleted. Try again in a moment.'), true);
    }
    setBusy(false);
  };

  const savePdf = async () => {
    const finished = chosen.filter(({ status }) => status === 'completed');
    if (busy) return;
    if (!finished.length) return say('None of these scans is finished yet.', true);
    setBusy(true);
    try {
      const [{ saveReportPdf }, ...details] = await Promise.all([import('@/lib/reportPdf'), ...finished.map(({ id }) => getScan(id))]);
      await saveReportPdf(details);
    } catch (error) {
      say(reasonOf(error, 'The PDF was not created. Try again in a moment.'), true);
    }
    setBusy(false);
  };

  const all = reports ? RESULTS : [...RESULTS, ...ENDINGS];
  const pages = data?.pagination;

  return (
    <>
      <PageTitle
        title={reports ? 'Reports' : 'Scans'}
        note={reports ? 'Finished scans, ready to read, share or download' : 'Every file you have checked'}
      />

      <section className="panel" aria-label={reports ? 'Reports' : 'Scans'}>
        <div className="flex flex-wrap gap-2 p-4 md:p-5">
          <label className="relative min-w-0 flex-1 basis-60">
            <Search size={16} strokeWidth={1.75} className="absolute top-1/2 left-3 -translate-y-1/2 text-mute" />
            <input
              ref={searchRef}
              type="search"
              defaultValue={q}
              onChange={(event) => search(event.target.value)}
              placeholder="File name or SHA-256"
              aria-label="Search by file name or SHA-256"
              className="control w-full pl-9"
            />
          </label>
          <Choice label="Result" value={show} options={all} onChange={(value) => change({ show: value === 'all' ? '' : value })} />
          <Choice label="Period" value={days} options={PERIODS} onChange={(value) => change({ days: value })} />
          <Choice label="Order" value={sort} options={ORDERS} onChange={(value) => change({ sort: value === 'newest' ? '' : value })} />
        </div>

        {chosen.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 border-t border-line bg-tint px-5 py-2.5">
            <span role="status" className="mr-auto font-medium text-ink">
              {chosen.length} chosen
            </span>
            <button type="button" onClick={savePdf} aria-disabled={busy} className="choice hover:bg-surface">
              <FileDown size={16} strokeWidth={1.75} />
              PDF
            </button>
            <button type="button" onClick={() => saveCsv(chosen)} className="choice hover:bg-surface">
              <FileDown size={16} strokeWidth={1.75} />
              CSV
            </button>
            <button type="button" onClick={() => setAsking(true)} className="choice text-danger hover:bg-surface hover:text-danger">
              <Trash2 size={16} strokeWidth={1.75} />
              Delete
            </button>
            <button type="button" onClick={() => setPicked(new Set())} className="choice hover:bg-surface">
              Clear choice
            </button>
          </div>
        )}

        <div className={`border-t border-line pt-3 transition-opacity ${isPlaceholderData ? 'opacity-60' : ''}`}>
          {isError && !data ? (
            <LoadFailed what={reports ? 'Your reports' : 'Your scans'} retry={refetch} />
          ) : !data ? (
            <RowsLoading rows={8} />
          ) : scans.length ? (
            <ScanRows scans={scans} base={reports ? '/reports' : '/scans'} chosen={picked} onChoose={choose} />
          ) : filtered ? (
            <Blank icon={Search} title="Nothing matches" text="Try another name, or widen the filters.">
              <button type="button" onClick={clear} className="btn btn-quiet btn-small">
                Clear filters
              </button>
            </Blank>
          ) : (
            <Blank
              icon={reports ? FileText : ScanLine}
              title={reports ? 'No reports yet' : 'No scans yet'}
              text="Upload a program, document, image or network capture to get your first result."
            >
              <Link href="/scans/new" className="btn btn-main btn-small">
                Scan a file
              </Link>
            </Blank>
          )}
        </div>

        {pages && pages.total > 0 && (
          <nav aria-label="Pages" className="flex items-center justify-between gap-4 border-t border-line px-5 py-3">
            <p className="tabular-nums">
              {pages.pages > 1 && `${(page - 1) * PER_PAGE + 1} to ${(page - 1) * PER_PAGE + scans.length} of `}
              {plural(pages.total, reports ? 'report' : 'scan')}
            </p>
            {pages.pages > 1 && (
              <div className="flex gap-1">
                <Turn to={page - 1} on={pages.has_prev} label="Previous page" icon={ArrowLeft} change={change} />
                <Turn to={page + 1} on={pages.has_next} label="Next page" icon={ArrowRight} change={change} />
              </div>
            )}
          </nav>
        )}
      </section>

      {asking && (
        <DeleteDialog
          count={chosen.length}
          name={chosen.length === 1 ? chosen[0].filename ?? undefined : undefined}
          busy={busy}
          onDelete={remove}
          onClose={() => setAsking(false)}
        />
      )}
    </>
  );
}

function Choice({ label, value, options, onChange }: { label: string; value: string; options: string[][]; onChange: (value: string) => void }) {
  return (
    <select aria-label={label} value={value} onChange={(event) => onChange(event.target.value)} className="control min-w-0 max-sm:flex-1 max-sm:basis-[45%]">
      {options.map(([key, text]) => (
        <option key={key} value={key}>
          {text}
        </option>
      ))}
    </select>
  );
}

function Turn({ to, on, label, icon: Icon, change }: {
  to: number;
  on: boolean;
  label: string;
  icon: typeof ArrowLeft;
  change: (changes: Record<string, string>) => void;
}) {
  return (
    <button type="button" aria-label={label} disabled={!on} onClick={() => change({ page: to > 1 ? String(to) : '' })} className="tool disabled:cursor-default disabled:bg-transparent disabled:text-line">
      <Icon size={18} strokeWidth={1.75} />
    </button>
  );
}

/** Spreadsheets run a cell that starts with one of these signs as a formula. */
const cell = (value: unknown) => `"${String(value ?? '').replace(/^[=+\-@]/, "'$&").replaceAll('"', '""')}"`;

export function toCsv(scans: ScanRow[]) {
  const rows = scans.map((scan) => [scan.filename, scan.verdict ?? scan.status, scan.score, scan.threats_found, scan.file_size, scan.created_at, scan.reviewed_at, scan.id]);
  return [['File', 'Result', 'Score', 'Findings to check', 'Bytes', 'Scanned', 'Reviewed', 'Scan'], ...rows]
    .map((row) => row.map(cell).join(','))
    .join('\r\n');
}

function saveCsv(scans: ScanRow[]) {
  const link = document.createElement('a');
  // The mark at the start makes Excel read the file as UTF-8.
  link.href = URL.createObjectURL(new Blob(['\ufeff', toCsv(scans)], { type: 'text/csv' }));
  link.download = 'threatforge-scans.csv';
  link.click();
  URL.revokeObjectURL(link.href);
}
