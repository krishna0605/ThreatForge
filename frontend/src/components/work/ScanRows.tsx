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
          const state = stateOf(scan);
          return (
            <li key={scan.id} className={`relative flex items-center gap-4 px-5 hover:bg-soft ${chosen?.has(scan.id) ? 'bg-tint hover:bg-tint' : ''}`}>
              {onChoose && (
                <label className="relative z-10 -my-1 -ml-2.5 grid size-10 shrink-0 cursor-pointer place-items-center">
                  <input type="checkbox" checked={chosen?.has(scan.id) ?? false} onChange={() => onChoose(scan.id)} aria-label={`Choose ${name}`} className="size-4 accent-brand" />
                </label>
              )}
              <div className={`grid min-w-0 flex-1 grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 py-3 ${COLUMNS} ${onChoose ? '-ml-2.5' : ''}`}>
                <div className="flex min-w-0 items-center gap-3">
                  <FileIcon kind={kindByName(name)} />
                  <div className="min-w-0">
                    <Link href={`${base}/${scan.id}`} className="block truncate font-medium text-ink after:absolute after:inset-0">
                      {name}
                    </Link>
                    <span className="block truncate text-sm text-mute">
                      {fileSize(scan.file_size)}
                      <span className="md:hidden">
                        {' · '}
                        {shortDate(scan.created_at)}
                      </span>
                    </span>
                  </div>
                </div>
                <div className="max-md:text-right">
                  <VerdictTag scan={scan} />
                  {state && <span className="block text-sm text-mute md:hidden">{state}</span>}
                </div>
                <span className="text-right text-ink tabular-nums max-md:hidden">{shownScore(scan) ?? ''}</span>
                <span className="pl-4 max-md:hidden">{state}</span>
                <time dateTime={scan.created_at} title={fullDate(scan.created_at)} className="text-right text-mute max-md:hidden">
                  {shortDate(scan.created_at)}
                </time>
              </div>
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
        <div key={i} className="flex h-[74px] items-center gap-3.5 px-5">
          <span className="waiting size-[42px] rounded-xl" />
          <span className="waiting h-3.5 rounded" style={{ width: `${34 - ((i * 7) % 16)}%` }} />
        </div>
      ))}
    </div>
  );
}
