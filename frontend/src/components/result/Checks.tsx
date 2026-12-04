import {
  Activity, BrainCircuit, Check as Tick, ChevronRight, CircleAlert, CircleDashed, FileText, Fingerprint, Image, Info, Layers, LoaderCircle, Minus, Network, type LucideIcon,
} from 'lucide-react';
import { describeState, toneFill, toneText } from '@/lib/scanResult';
import type { Check, ScanDetail } from '@/lib/scans';

const ICONS: Record<string, LucideIcon> = {
  'Nothing found': Tick,
  'Found something': CircleAlert,
  'Small sign': Info,
  'Could not run': CircleDashed,
};

export function CheckState({ check, scan, short = false }: { check: Check; scan: Pick<ScanDetail, 'findings'>; short?: boolean }) {
  const { label, tone } = describeState(check, scan);
  const Icon = ICONS[label] ?? Minus;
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
  return (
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
  );
}

/** Everything the scan did and did not do. */
export function CheckTable({ scan }: { scan: ScanDetail }) {
  return (
    <ul className="divide-y divide-line">
      {scan.checks.map((check) => (
        <li key={check.id} className="grid items-start gap-x-6 gap-y-0.5 py-3 first:pt-0 last:pb-0 sm:grid-cols-[180px_152px_1fr] print:break-inside-avoid">
          {onOpen && check.id !== 'file' ? (
            <button type="button" onClick={() => onOpen(check.id)} className="justify-self-start text-left font-medium text-ink hover:text-accent">
              {check.name}
            </button>
          ) : (
            <span className="font-medium text-ink">{check.name}</span>
          )}
          <CheckState check={check} scan={scan} />
          <span className="[overflow-wrap:anywhere]">{check.reason}</span>
        </li>
      ))}
    </ul>
  );
}
