'use client';

import Link from 'next/link';
import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import { Download, FileDown, FileText, LoaderCircle, Plus, ScanLine, Search, Share2, Trash2 } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { plural } from '@/lib/format';
import { deleteScans, isRunning, useOverview, useScans, type ScanRow } from '@/lib/scans';
import { DeleteDialog } from './Dialog';
import { reasonOf, say } from './Notice';
import Pager from './Pager';
import ScanRows, { RowsLoading } from './ScanRows';
import ShareDialog from './ShareDialog';
import { Blank, LoadFailed, PageTitle } from './States';
import { saveCsv, savePdf } from './save';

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
  const [leaving, setLeaving] = useState<ScanRow[]>([]);
  const [sharing, setSharing] = useState('');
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
      const { deleted } = await deleteScans(leaving.map(({ id }) => id));
      say(`${plural(deleted, 'scan')} deleted`);
      setPicked(new Set());
      setLeaving([]);
      if (deleted === scans.length && page > 1) change({ page: String(page - 1) });
      client.invalidateQueries({ queryKey: ['scans'] });
      client.invalidateQueries({ queryKey: ['overview'] });
    } catch (error) {
      say(reasonOf(error, 'The scans were not deleted. Try again in a moment.'), true);
    }
    setBusy(false);
  };

  const savePdfs = async () => {
    if (busy) return;
    setBusy(true);
    await savePdf(chosen);
    setBusy(false);
  };

  const all = reports ? RESULTS : [...RESULTS, ...ENDINGS];
  const pages = data?.pagination;

  return (
    <>
      <PageTitle
        title={reports ? 'Reports' : 'Scans'}
        note={reports ? 'Finished scans, ready to read, share or download' : 'Every file you have checked'}
      >
        <Link href="/scans/new" className="btn btn-main btn-small">
          <Plus size={18} strokeWidth={1.75} />
          New scan
        </Link>
      </PageTitle>

      <section className="panel sheet" aria-label={reports ? 'Reports' : 'Scans'}>
        <div className="flex flex-wrap gap-2">
          <label className="relative mr-auto min-w-0 flex-1 basis-60 sm:max-w-[360px]">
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

        {reports && <Totals />}

        {chosen.length > 0 && (
          <div className="mt-4 flex flex-wrap items-center gap-2 rounded-xl bg-tint px-4 py-2">
            <span role="status" className="mr-auto font-medium text-ink">
              {chosen.length} chosen
            </span>
            <button type="button" onClick={savePdfs} aria-disabled={busy} className="choice hover:bg-surface">
              <FileDown size={16} strokeWidth={1.75} />
              PDF
            </button>
            <button type="button" onClick={() => saveCsv(chosen)} className="choice hover:bg-surface">
              <FileDown size={16} strokeWidth={1.75} />
              CSV
            </button>
            <button type="button" onClick={() => setLeaving(chosen)} className="choice text-danger hover:bg-surface hover:text-danger">
              <Trash2 size={16} strokeWidth={1.75} />
              Delete
            </button>
            <button type="button" onClick={() => setPicked(new Set())} className="choice hover:bg-surface">
              Clear choice
            </button>
          </div>
        )}

        <div className={`mt-5 transition-opacity ${isPlaceholderData ? 'opacity-60' : ''}`}>
          {isError && !data ? (
            <LoadFailed what={reports ? 'Your reports' : 'Your scans'} retry={refetch} />
          ) : !data ? (
            <RowsLoading rows={8} />
          ) : scans.length ? (
            <ScanRows
              scans={scans}
              reports={reports}
              chosen={picked}
              onChoose={choose}
              actions={(scan) => <Actions scan={scan} onShare={() => setSharing(scan.id)} onDelete={() => setLeaving([scan])} />}
            />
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
          <Pager page={page} perPage={PER_PAGE} total={pages.total} what={reports ? 'report' : 'scan'} onTurn={(to) => change({ page: to > 1 ? String(to) : '' })} />
        )}
      </section>

      {sharing && <ShareDialog scanId={sharing} onClose={() => setSharing('')} />}
      {leaving.length > 0 && (
        <DeleteDialog
          count={leaving.length}
          name={leaving.length === 1 ? leaving[0].filename ?? undefined : undefined}
          busy={busy}
          onDelete={remove}
          onClose={() => setLeaving([])}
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

/** What can be done with one scan without opening it. */
function Actions({ scan, onShare, onDelete }: { scan: ScanRow; onShare: () => void; onDelete: () => void }) {
  const [busy, setBusy] = useState(false);
  const name = scan.filename ?? 'Unnamed file';
  const pdf = async () => {
    if (busy) return;
    setBusy(true);
    await savePdf([scan]);
    setBusy(false);
  };
  if (isRunning(scan)) return null;
  return (
    <>
      {scan.status === 'completed' && (
        <>
          <button type="button" onClick={pdf} aria-disabled={busy} aria-label={`Save ${name} as PDF`} title="Save as PDF" className="tool size-9">
            {busy ? <LoaderCircle size={17} strokeWidth={2} className="animate-spin" /> : <Download size={17} strokeWidth={1.75} />}
          </button>
          <button type="button" onClick={onShare} aria-label={`Share ${name}`} title="Share" className="tool size-9">
            <Share2 size={17} strokeWidth={1.75} />
          </button>
        </>
      )}
      <button type="button" onClick={onDelete} aria-label={`Delete ${name}`} title="Delete" className="tool size-9 hover:text-danger">
        <Trash2 size={17} strokeWidth={1.75} />
      </button>
    </>
  );
}

/** How all finished scans ended, whatever the filters show. */
function Totals() {
  const { data } = useOverview();
  if (!data) return <p className="mt-4 h-6" />;
  const { total, running, failed, clean, suspicious, malicious, incomplete } = data.counts;
  const parts = [
    plural(total - running - failed, 'report'),
    ...Object.entries({ clean, suspicious, malicious, incomplete }).flatMap(([name, count]) => (count ? `${count} ${name}` : [])),
  ];
  return (
    <ul aria-label="All reports" className="mt-4 flex flex-wrap gap-x-2.5 text-sm">
      {parts.map((part, i) => (
        <li key={part} className={i ? "before:mr-2.5 before:text-mute before:content-['·']" : 'font-medium text-ink'}>
          {part}
        </li>
      ))}
    </ul>
  );
}
