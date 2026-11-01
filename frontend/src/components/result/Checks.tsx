import { Check as Tick, CircleAlert, CircleDashed, Info, Minus, type LucideIcon } from 'lucide-react';
import { describeState, toneText } from '@/lib/scanResult';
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

/** Everything the scan did and did not do. */
export function CheckTable({ scan, onOpen }: { scan: ScanDetail; onOpen?: (checkId: string) => void }) {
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
