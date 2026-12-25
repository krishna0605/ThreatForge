import {
  Activity, BadgeCheck, BrainCircuit, Check as Tick, ChevronRight, CircleAlert, CircleDashed, FileText, Fingerprint, Image, Info, Layers, LibraryBig, LoaderCircle, Minus, Network,
  type LucideIcon,
} from 'lucide-react';
import { shortTime } from '@/lib/format';
import { describeState, toneFill, toneText } from '@/lib/scanResult';
import type { Check, ScanDetail } from '@/lib/scans';

const ICONS: Partial<Record<Check['state'], LucideIcon>> = { clear: Tick, found: CircleAlert, failed: CircleDashed };

export function CheckState({ check, scan, short = false }: { check: Check; scan: Pick<ScanDetail, 'findings'>; short?: boolean }) {
  const { label, tone } = describeState(check, scan);
  const Icon = check.state === 'found' && tone === 'neutral' ? Info : (ICONS[check.state] ?? Minus);
  return (
    <span className={`inline-flex items-center gap-2 whitespace-nowrap ${toneText[tone]}`}>
      <Icon size={16} strokeWidth={2} className="shrink-0" />
      <span className={short ? 'sr-only' : 'font-medium'}>{label}</span>
    </span>
  );
}

const ENDED: Record<string, [LucideIcon, string, string]> = {
  clear: [Tick, 'Done', 'text-accent'],
  // What it means is only known when all checks are done.
  found: [Tick, 'Done', 'text-accent'],
  failed: [CircleDashed, 'Could not run', 'text-ink'],
};

/** The checks of a running scan, each ticked off as soon as it ends. */
export function CheckProgress({ checks }: { checks: NonNullable<ScanDetail['progress']> }) {
  const done = checks.filter(({ state }) => state).length;
  return (
    <>
      <div role="progressbar" aria-label="Finished checks" aria-valuemax={checks.length} aria-valuenow={done} className="mb-6 h-1.5 overflow-hidden rounded-full bg-line">
        <span className="block h-full origin-left rounded-full bg-accent transition-transform duration-300" style={{ transform: `scaleX(${done / checks.length})` }} />
      </div>
      <ul className="grid gap-x-8 gap-y-3 sm:grid-cols-2 lg:grid-cols-4">
        {checks.map(({ id, name, state }) => {
          const [Icon, label, color] = state ? (ENDED[state] ?? [Minus, 'Not needed', 'text-mute']) : [LoaderCircle, 'Running', 'text-mute'];
          return (
            <li key={id} className={`flex items-center gap-2.5 ${state ? 'text-ink' : 'text-mute'}`}>
              <Icon size={18} strokeWidth={2} className={`shrink-0 ${color} ${state ? '' : 'animate-spin'}`} />
              <span>{name}</span>
              <span className="sr-only">{label}</span>
            </li>
          );
        })}
      </ul>
    </>
  );
}

/** Everything the scan did and did not do. */
export function CheckTable({ scan }: { scan: ScanDetail }) {
  return (
    <ul className="divide-y divide-line">
      {scan.checks.map((check) => (
        <li key={check.id} className="grid items-start gap-x-6 gap-y-0.5 py-3 first:pt-0 last:pb-0 sm:grid-cols-[180px_140px_1fr_64px] print:break-inside-avoid">
          <span className="font-medium text-ink">{check.name}</span>
          <CheckState check={check} scan={scan} />
          <span className="[overflow-wrap:anywhere]">{check.reason}</span>
          {typeof check.ms === 'number' && <span className="text-mute tabular-nums sm:text-right">{shortTime(check.ms)}</span>}
        </li>
      ))}
    </ul>
  );
}

const PICTURES: Record<string, LucideIcon> = {
  malware: BrainCircuit,
  signature: BadgeCheck,
  known_files: LibraryBig,
  rules: Fingerprint,
  entropy: Activity,
  program: Layers,
  hidden_data: Image,
  network: Network,
  strings: FileText,
};

/** How every check ended, each with the way to its details. */
export function CheckList({ scan, onOpen }: { scan: ScanDetail; onOpen: (checkId: string) => void }) {
  return (
    <ul className="divide-y divide-line">
      {scan.checks
        .filter(({ id }) => id in PICTURES)
        .map((check) => {
          const { label, tone } = describeState(check, scan);
          const Icon = PICTURES[check.id];
          return (
            <li key={check.id}>
              <button type="button" onClick={() => onOpen(check.id)} className="group flex min-h-12 w-full items-center gap-3 py-2 text-left text-ink hover:text-accent">
                <Icon size={18} strokeWidth={1.75} className="shrink-0 text-accent" />
                <span className="min-w-0 flex-1 truncate">{check.name}</span>
                <span className={`rounded-lg px-2.5 py-0.5 text-[0.8125rem] leading-5 font-medium whitespace-nowrap ${toneFill[tone]} ${toneText[tone]}`}>{label}</span>
                <ChevronRight size={16} strokeWidth={1.75} className="shrink-0 text-mute group-hover:text-accent" />
              </button>
            </li>
          );
        })}
    </ul>
  );
}
