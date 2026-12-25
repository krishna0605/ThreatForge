'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import { ArrowLeft, Braces, CircleCheck, Download, EllipsisVertical, FileText, FileX, LoaderCircle, RotateCw, Share2, Trash2 } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { CheckDetail } from '@/components/result/CheckDetail';
import { CheckList, CheckProgress, CheckState } from '@/components/result/Checks';
import { FileFacts } from '@/components/result/FileFacts';
import { Findings, SeverityTag } from '@/components/result/Findings';
import { ScoreSteps } from '@/components/result/ScoreSteps';
import { ScoreRing } from '@/components/result/Verdict';
import { ApiError } from '@/lib/api';
import { duration, fileSize, fullDate } from '@/lib/format';
import { deleteScans, isRunning, retryScan, reviewScan, useScan, type ScanDetail } from '@/lib/scans';
import { describeResult, describeState, explain, findingsOf, isSerious, shownScore } from '@/lib/scanResult';
import { DeleteDialog } from './Dialog';
import Menu from './Menu';
import { reasonOf, say } from './Notice';
import { ReviewDialog } from './ReviewDialog';
import { FileIcon } from './ScanRows';
import ShareDialog from './ShareDialog';
import { Blank, LoadFailed } from './States';
import { saveData, savePdf } from './save';

export default function ScanPage({ id }: { id: string }) {
  const client = useQueryClient();
  const { data: scan, error, refetch } = useScan(id);
  const status = scan?.status;
  const statusRef = useRef(status);

  // Lists and counts change when a scan ends.
  useEffect(() => {
    if (statusRef.current && status !== statusRef.current) {
      ['scans', 'overview', 'notifications'].forEach((key) => client.invalidateQueries({ queryKey: [key] }));
    }
    statusRef.current = status;
  }, [client, status]);

  if (error && !scan) {
    const missing = error instanceof ApiError && error.status === 404;
    return (
      <section className="panel">
        {missing ? (
          <Blank alone icon={FileX} title="This scan does not exist" text="It may have been deleted, or it belongs to another account.">
            <Link href="/scans" className="btn btn-quiet btn-small">
              All scans
            </Link>
          </Blank>
        ) : (
          <LoadFailed what="This scan" retry={refetch} />
        )}
      </section>
    );
  }
  if (!scan) {
    return (
      <div role="status" aria-label="Loading the scan" className="space-y-5">
        <div className="waiting mt-9 h-12 max-w-sm rounded-xl" />
        <div className="waiting h-72 rounded-3xl" />
        <div className="waiting h-80 rounded-3xl" />
      </div>
    );
  }
  return (
    <>
      <Head scan={scan} />
      {isRunning(scan) ? <Progress scan={scan} /> : <Answer scan={scan} />}
      {scan.status === 'completed' && scan.checks.length > 0 && <Tabs scan={scan} />}
    </>
  );
}

function Head({ scan }: { scan: ScanDetail }) {
  const router = useRouter();
  const client = useQueryClient();
  const [open, setOpen] = useState<'share' | 'delete' | null>(null);
  const [busy, setBusy] = useState(false);
  const file = scan.files[0];
  const finished = scan.status === 'completed';

  const remove = async () => {
    if (busy) return;
    setBusy(true);
    try {
      await deleteScans([scan.id]);
      client.invalidateQueries({ queryKey: ['scans'] });
      client.invalidateQueries({ queryKey: ['overview'] });
      say('Scan deleted');
      router.push('/scans');
    } catch (error) {
      say(reasonOf(error, 'The scan was not deleted. Try again in a moment.'), true);
      setBusy(false);
    }
  };

  return (
    <div className="mb-6">
      <Link href="/scans" className="link mb-4">
        <ArrowLeft size={16} strokeWidth={1.75} />
        Scans
      </Link>
      <div className="flex flex-wrap items-center gap-x-6 gap-y-4">
        <div className="flex min-w-0 flex-1 basis-80 items-center gap-4">
          <FileIcon kind={scan.kind ?? 'other'} large />
          <div className="min-w-0">
            <h1 className="page-title [overflow-wrap:anywhere]">{file?.filename ?? 'Unnamed file'}</h1>
            <p>
              {[scan.kind_label, fileSize(file?.file_size), fullDate(scan.created_at)].filter(Boolean).join(' · ')}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {finished && (
            <>
              <button type="button" onClick={() => savePdf([scan])} className="btn btn-main btn-small">
                <Download size={18} strokeWidth={1.75} />
                Save as PDF
              </button>
              <button type="button" onClick={() => setOpen('share')} className="btn btn-quiet btn-small">
                <Share2 size={18} strokeWidth={1.75} />
                Share
              </button>
            </>
          )}
          {!isRunning(scan) && (
            <Menu label="More actions" button={<EllipsisVertical size={18} strokeWidth={1.75} />} className="w-56 max-sm:right-auto max-sm:left-0">
              {(close) => (
                <>
                  {finished && (
                    <>
                      <Link href={`/reports/${scan.id}`} className="menu-item">
                        <FileText size={18} strokeWidth={1.75} />
                        Read as a report
                      </Link>
                      <button type="button" onClick={() => { void saveData(scan); close(); }} className="menu-item">
                        <Braces size={18} strokeWidth={1.75} />
                        Save as data (JSON)
                      </button>
                    </>
                  )}
                  <button type="button" onClick={() => { setOpen('delete'); close(); }} className="menu-item text-danger hover:text-danger">
                    <Trash2 size={18} strokeWidth={1.75} />
                    Delete scan
                  </button>
                </>
              )}
            </Menu>
          )}
        </div>
      </div>
      {open === 'share' && <ShareDialog scanId={scan.id} onClose={() => setOpen(null)} />}
      {open === 'delete' && <DeleteDialog count={1} name={file?.filename} busy={busy} onDelete={remove} onClose={() => setOpen(null)} />}
    </div>
  );
}

function Progress({ scan }: { scan: ScanDetail }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  const seconds = Math.max(0, Math.round((now - new Date(scan.created_at).getTime()) / 1000));
  return (
    <section className="panel p-6 sm:p-8">
      <div className="flex items-center gap-5">
        <LoaderCircle size={32} strokeWidth={1.5} className="shrink-0 animate-spin text-accent" />
        <div>
          <h2 role="status" className="heading">
            {scan.status === 'queued' ? 'Waiting for its turn' : 'Checking the file'}
          </h2>
          <p className="mt-1">
            The result appears here by itself. You can leave this page in the meantime.
            {seconds > 2 && <span className="text-mute tabular-nums"> Started {duration(seconds)} ago.</span>}
          </p>
          {seconds > 90 && <p className="mt-1">This takes longer than usual. The analysis service may still be starting.</p>}
        </div>
      </div>
      {scan.progress && (
        <div className="mt-7 border-t border-line pt-6">
          <CheckProgress checks={scan.progress} />
        </div>
      )}
    </section>
  );
}

function Answer({ scan }: { scan: ScanDetail }) {
  const client = useQueryClient();
  const [reviewing, setReviewing] = useState(false);
  const [busy, setBusy] = useState(false);
  const { title, text, next } = explain(scan);
  const reviewable = scan.status === 'completed' && (scan.verdict !== 'clean' || scan.reviewed_at);
  const refresh = () => ['scan', 'scans', 'overview'].forEach((key) => client.invalidateQueries({ queryKey: [key] }));

  const act = async (work: () => Promise<unknown>, failure: string) => {
    if (busy) return;
    setBusy(true);
    try {
      await work();
      refresh();
    } catch (error) {
      say(reasonOf(error, failure), true);
    }
    setBusy(false);
  };

  return (
    <section aria-label="Result" className="panel welcome">
      <Strip scan={scan} />
      <div className="grid gap-x-14 gap-y-7 border-t border-line p-[clamp(18px,2.35vw,30px)] lg:grid-cols-2">
        <div>
          <h2 className="heading text-balance">{title}</h2>
          <p className="mt-2">{text}</p>
        </div>
        <div>
          <h2 className="font-semibold tracking-[-0.02em] text-ink">What to do next</h2>
          <p className="mt-1.5">{next}</p>
          <div className="mt-4 flex flex-wrap items-center gap-3 empty:hidden">
            {scan.can_retry && (
              <button
                type="button"
                aria-disabled={busy}
                onClick={() => act(() => retryScan(scan.id), 'The scan did not start. Try again in a moment.')}
                className="btn btn-quiet btn-small"
              >
                <RotateCw size={18} strokeWidth={1.75} />
                Run again
              </button>
            )}
            {reviewable && !scan.reviewed_at && (
              <button type="button" onClick={() => setReviewing(true)} className="btn btn-quiet btn-small">
                <CircleCheck size={18} strokeWidth={1.75} />
                Mark as reviewed
              </button>
            )}
          </div>
          {scan.reviewed_at && (
            <div className="mt-4 rounded-xl bg-soft p-4">
              <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
                <p className="mr-auto font-medium text-ink">Reviewed on {fullDate(scan.reviewed_at)}</p>
                <button type="button" onClick={() => setReviewing(true)} className="link">
                  {scan.review_note ? 'Edit note' : 'Add note'}
                </button>
                <button type="button" onClick={() => act(() => reviewScan(scan.id, false), 'Nothing was changed. Try again in a moment.')} className="link">
                  Undo
                </button>
              </div>
              {scan.review_note && <p className="mt-1 whitespace-pre-line [overflow-wrap:anywhere]">{scan.review_note}</p>}
            </div>
          )}
        </div>
      </div>
      {reviewing && <ReviewDialog scan={scan} onClose={() => setReviewing(false)} onSaved={refresh} />}
    </section>
  );
}

/** The result in one line: score, worst finding, state, time and how many checks found something. */
function Strip({ scan }: { scan: ScanDetail }) {
  const ran = scan.checks.filter(({ id, state }) => id !== 'file' && (state === 'clear' || state === 'found'));
  const flagged = ran.filter(({ id }) => findingsOf(scan, id).some(isSerious));
  const worst = scan.findings[0]?.severity;
  const facts: [string, React.ReactNode][] = [
    ['Worst finding', worst ? <SeverityTag key="worst" severity={worst} /> : 'None'],
    ['Status', scan.status === 'failed' ? 'Failed' : scan.reviewed_at ? 'Reviewed' : scan.verdict && scan.verdict !== 'clean' ? 'Needs review' : 'Completed'],
    ['Duration', duration(scan.duration_seconds)],
    ['Flagged checks', ran.length ? `${flagged.length} of ${ran.length}` : ''],
  ];
  return (
    <div className="flex flex-wrap items-center gap-x-10 gap-y-5 p-[clamp(18px,2.35vw,30px)]">
      <div className="flex min-w-[230px] items-center gap-4">
        <ScoreRing scan={scan} />
        <div>
          <p className="text-[0.8125rem] leading-5 text-mute">Threat score</p>
          <p className="text-[1.625rem] leading-8 font-semibold tracking-[-0.035em] text-ink">{describeResult(scan).label}</p>
        </div>
      </div>
      <dl className="grid min-w-0 flex-1 basis-full grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-4 lg:basis-0">
        {facts
          .filter(([, value]) => value)
          .map(([name, value]) => (
            <div key={name} className="sm:border-l sm:border-line sm:pl-6 max-lg:first:border-0 max-lg:first:pl-0">
              <dt className="text-[0.8125rem] leading-5 text-mute">{name}</dt>
              <dd className="mt-0.5 font-medium whitespace-nowrap text-ink tabular-nums">{value}</dd>
            </div>
          ))}
      </dl>
    </div>
  );
}

const TABS = [
  ['malware', 'Malware model'],
  ['signature', 'Signature'],
  ['known_files', 'Known files'],
  ['rules', 'Rules'],
  ['entropy', 'Randomness'],
  ['program', 'Program'],
  ['hidden_data', 'Hidden data'],
  ['network', 'Network'],
  ['strings', 'Text'],
];

function Tabs({ scan }: { scan: ScanDetail }) {
  const tabs = [['overview', 'Overview'], ...TABS.filter(([key]) => scan.checks.some(({ id }) => id === key))];
  const [active, setActive] = useState(() => {
    const wanted = window.location.hash.slice(1);
    return tabs.some(([key]) => key === wanted) ? wanted : 'overview';
  });
  const listRef = useRef<HTMLDivElement>(null);

  const open = (key: string, focus = false) => {
    setActive(key);
    window.history.replaceState(null, '', key === 'overview' ? window.location.pathname : `#${key}`);
    const tab = listRef.current?.querySelector<HTMLElement>(`#tab-${key}`);
    if (focus) tab?.focus();
    tab?.scrollIntoView({ block: 'nearest', inline: 'center' });
  };
  const onKeyDown = (event: React.KeyboardEvent) => {
    const at = tabs.findIndex(([key]) => key === active);
    const to = { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: tabs.length - 1 }[event.key];
    if (to === undefined) return;
    event.preventDefault();
    open(tabs[(to + tabs.length) % tabs.length][0], true);
  };
  const check = scan.checks.find(({ id }) => id === active);

  return (
    <div className="mt-6">
      <div ref={listRef} role="tablist" aria-label="Details" onKeyDown={onKeyDown} className="relative flex gap-x-7 overflow-x-auto border-b border-line px-1 [scrollbar-width:none] lg:justify-between">
        {tabs.map(([key, label]) => {
          const own = scan.checks.find(({ id }) => id === key);
          return (
            <button
              key={key}
              id={`tab-${key}`}
              type="button"
              role="tab"
              aria-selected={active === key}
              aria-controls="tab-panel"
              tabIndex={active === key ? 0 : -1}
              onClick={() => open(key)}
              className="tab"
            >
              {label}
              {own && <Dot check={own} scan={scan} />}
            </button>
          );
        })}
      </div>
      <div id="tab-panel" role="tabpanel" aria-labelledby={`tab-${active}`} tabIndex={0} key={active} className="appear mt-5 rounded-3xl">
        {check ? <OneCheck scan={scan} check={check} /> : <Overview scan={scan} onOpen={open} />}
      </div>
    </div>
  );
}

/** Marks a tab that is worth opening. What it means is read out instead of the color. */
function Dot({ check, scan }: { check: ScanDetail['checks'][number]; scan: ScanDetail }) {
  const { label, tone } = describeState(check, scan);
  const look = { bad: 'bg-danger', warning: 'border-[1.5px] border-caution', good: '', neutral: '' }[tone];
  return (
    <>
      {look && <span aria-hidden className={`size-[7px] rounded-full ${look}`} />}
      <span className="sr-only">, {label}</span>
    </>
  );
}

const PART = 'panel p-[clamp(18px,2.35vw,30px)]';

function Overview({ scan, onOpen }: { scan: ScanDetail; onOpen: (key: string) => void }) {
  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
      <section className={PART}>
        <h2 className="heading mb-4">File details</h2>
        <FileFacts scan={scan} />
      </section>
      <section className={PART}>
        <h2 className="heading mb-3">Findings summary</h2>
        <CheckList scan={scan} onOpen={onOpen} />
      </section>
      {scan.findings.length > 0 && (
        <section className={`${PART} lg:col-span-2`}>
          <h2 className="heading mb-5">Why this result</h2>
          <Findings findings={scan.findings} />
        </section>
      )}
      {scan.findings.length > 0 && shownScore(scan) !== null && (
        <section className={`${PART} lg:col-span-2`}>
          <h2 className="heading mb-3">How the score adds up</h2>
          <ScoreSteps scan={scan} />
        </section>
      )}
    </div>
  );
}

function OneCheck({ scan, check }: { scan: ScanDetail; check: ScanDetail['checks'][number] }) {
  const findings = findingsOf(scan, check.id);
  const failed = check.state === 'failed';
  return (
    <section className={PART}>
      <div className="flex flex-wrap items-center gap-x-5 gap-y-1">
        <h2 className="heading">{check.name}</h2>
        <CheckState check={check} scan={scan} />
      </div>
      <p className="mt-1.5 max-w-[68ch]">
        {check.reason}
        {check.state === 'off' && ' Start a new scan with this check switched on to see a result here.'}
        {failed && ' The result of the scan does not include this check.'}
      </p>
      {findings.length > 0 && (
        <div className="mt-6 rounded-2xl bg-soft p-5">
          <Findings findings={findings} />
        </div>
      )}
      {check.result && (
        <div className="mt-7 border-t border-line pt-7">
          <CheckDetail check={check} />
        </div>
      )}
    </section>
  );
}
