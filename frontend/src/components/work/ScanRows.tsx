import Link from 'next/link';
import { File, FileArchive, FileCode, FileCog, FileImage, FileMusic, FileText, Network, type LucideIcon } from 'lucide-react';
import { VerdictTag } from '@/components/result/Verdict';
import { kindByName, type FileKind } from '@/lib/fileKind';
import { duration, fileSize, fullDate, shortDate } from '@/lib/format';
import { shownScore } from '@/lib/scanResult';
import { isRunning, type ScanRow } from '@/lib/scans';

const ICONS: Record<FileKind, LucideIcon> = {
  program: FileCog,
  image: FileImage,
  capture: Network,
  document: FileText,
  archive: FileArchive,
  media: FileMusic,
  text: FileCode,
  other: File,
};

export function FileIcon({ kind, large = false, small = false }: { kind: string; large?: boolean; small?: boolean }) {
  const Icon = ICONS[kind as FileKind] ?? File;
  return (
    <span data-kind={kind} className={`stamp ${large ? 'size-14 rounded-2xl' : small ? 'size-9' : ''}`}>
      <Icon size={large ? 26 : small ? 18 : 20} strokeWidth={1.75} />
    </span>
  );
}

const needsReview = (scan: ScanRow) => scan.status === 'completed' && !!scan.verdict && scan.verdict !== 'clean' && !scan.reviewed_at;

export function stateOf(scan: ScanRow) {
  if (isRunning(scan)) return scan.status === 'queued' ? 'Waiting' : 'Running';
  if (needsReview(scan)) return 'Needs review';
  if (scan.reviewed_at) return 'Reviewed';
  return scan.status === 'completed' ? 'Completed' : '';
}

interface Props {
  scans: ScanRow[];
  reports: boolean;
  chosen: Set<string>;
  onChoose: (id: string) => void;
  /** The buttons at the end of a row. */
  actions: (scan: ScanRow) => React.ReactNode;
}

const COLUMNS =
  'grid items-center gap-x-4 px-1.5 max-sm:px-0 grid-cols-[24px_minmax(0,1fr)_auto] md:grid-cols-[24px_minmax(0,1fr)_152px_104px_120px] lg:grid-cols-[24px_minmax(0,1fr)_168px_84px_84px_112px_120px]';

/** Scans as rows. The whole row opens the scan, or its report. */
export default function ScanRows({ scans, reports, chosen, onChoose, actions }: Props) {
  return (
    <>
      <div aria-hidden className={`border-b border-line pb-3 text-[0.8125rem] text-mute max-md:hidden ${COLUMNS}`}>
        <span />
        <span>File</span>
        <span>Result</span>
        <span className="max-lg:hidden">{reports ? 'Score' : 'Findings'}</span>
        <span className="max-lg:hidden">{reports ? 'Findings' : 'Duration'}</span>
        <span>Scanned</span>
        <span className="text-right">Actions</span>
      </div>
      <ul className="divide-y divide-line">
        {scans.map((scan) => {
          const name = scan.filename ?? 'Unnamed file';
          const score = shownScore(scan);
          // A zero next to an incomplete scan would read as clean.
          const findings = scan.threats_found || (scan.verdict && scan.verdict !== 'incomplete' ? 0 : '');
          const time = duration(scan.duration_seconds);
          return (
            <li key={scan.id} className={`relative py-3.5 ${COLUMNS} ${chosen.has(scan.id) ? 'bg-tint' : 'hover:bg-tint/60'}`}>
              <label className="relative z-10 -m-2 grid size-10 cursor-pointer place-items-center">
                <input type="checkbox" checked={chosen.has(scan.id)} onChange={() => onChoose(scan.id)} aria-label={`Choose ${name}`} className="size-4 accent-brand" />
              </label>
              <div className="flex min-w-0 items-center gap-3.5">
                <FileIcon kind={kindByName(name)} />
                <div className="min-w-0">
                  <Link href={`${reports ? '/reports' : '/scans'}/${scan.id}`} className="block truncate font-medium text-ink after:absolute after:inset-0">
                    {name}
                  </Link>
                  <span className="block truncate text-[0.8125rem] leading-5 text-mute">
                    {fileSize(scan.file_size)}
                    {stateOf(scan) && <span className="max-sm:hidden"> · {stateOf(scan)}</span>}
                  </span>
                </div>
              </div>
              <div className="flex items-center gap-2.5 max-md:flex-col max-md:items-end max-md:gap-0.5">
                <VerdictTag scan={scan} />
                {!reports && score !== null && <span title="Score, of 100" className="text-[0.8125rem] text-mute tabular-nums max-md:hidden">{score}</span>}
                <span className="text-[0.8125rem] leading-5 text-mute md:hidden">{shortDate(scan.created_at)}</span>
              </div>
              <span className="text-ink tabular-nums max-lg:hidden">{reports ? score !== null && <>{score}<span className="text-mute">/100</span></> : findings}</span>
              <span className="tabular-nums max-lg:hidden">{reports ? findings : time}</span>
              <time dateTime={scan.created_at} title={fullDate(scan.created_at)} className="max-md:hidden">
                {shortDate(scan.created_at)}
              </time>
              <div className="relative z-10 -mr-1.5 flex justify-end max-md:hidden">{actions(scan)}</div>
            </li>
          );
        })}
      </ul>
    </>
  );
}

export function RowsLoading({ rows = 5, what = 'scans' }: { rows?: number; what?: string }) {
  return (
    <div role="status" aria-label={`Loading ${what}`} className="divide-y divide-line">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="flex h-[74px] items-center gap-3.5 px-1.5">
          <span className="waiting size-[42px] rounded-xl" />
          <span className="waiting h-3.5 rounded" style={{ width: `${34 - ((i * 7) % 16)}%` }} />
        </div>
      ))}
    </div>
  );
}
