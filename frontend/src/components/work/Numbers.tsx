import Link from 'next/link';
import { plural } from '@/lib/format';
import type { Overview } from '@/lib/scans';

const FOUND_BY: Record<string, string> = {
  malware: 'Malware model',
  yara: 'Detection rules',
  entropy: 'Randomness',
  pe_header: 'Program structure',
  steganography: 'Hidden data',
  network: 'Network traffic',
  strings: 'Text inside the file',
};

/** What this workspace has scanned and found so far. */
export default function Numbers({ data: { counts, activity, found } }: { data: Overview }) {
  const sources = Object.entries(found).sort(([, a], [, b]) => b - a);
  const most = Math.max(1, ...activity.map(({ scans }) => scans));
  const week = activity.reduce((sum, { scans }) => sum + scans, 0);
  const results = [
    ['Scans', counts.total, ''],
    ['Clean', counts.clean, 'clean'],
    ['Suspicious', counts.suspicious, 'suspicious'],
    ['Malicious', counts.malicious, 'malicious'],
    ['Incomplete', counts.incomplete, 'incomplete'],
  ] as const;

  return (
    <div className="border-t border-line px-6 pt-6 pb-7 max-sm:px-4">
      <dl className="grid grid-cols-2 gap-x-6 gap-y-5 sm:grid-cols-5">
        {results.map(([label, count, show]) => (
          <div key={label} className="flex flex-col">
            <dt className="order-1 text-mute">{label}</dt>
            <dd className="text-[1.75rem] leading-9 font-[560] tracking-[-0.03em] tabular-nums">
              <Link href={show ? `/scans?show=${show}` : '/scans'} className="text-ink hover:text-accent">
                {count.toLocaleString()}
              </Link>
            </dd>
          </div>
        ))}
      </dl>
      <div className="mt-8 grid gap-x-12 gap-y-8 md:grid-cols-2">
        <section>
          <h3 className="text-base font-semibold tracking-[-0.02em]">Last 7 days</h3>
          <p className="text-mute">{plural(week, 'scan')}, the solid blue part needed a closer look</p>
          <ol className="mt-4 grid grid-cols-7 gap-2">
            {activity.map(({ date, scans, flagged }) => {
              const day = new Date(`${date}T12:00`);
              return (
                <li key={date} title={`${plural(scans, 'scan')}, ${flagged} flagged`} className="flex flex-col items-center gap-1.5 text-sm">
                  <span className="text-ink tabular-nums">{scans}</span>
                  <span aria-hidden className="flex h-28 w-full max-w-9 flex-col justify-end">
                    <span className="flex min-h-0.5 flex-col justify-end overflow-hidden rounded-t bg-accent/30" style={{ height: `${(scans / most) * 100}%` }}>
                      {flagged > 0 && <span className="bg-accent" style={{ height: `${(flagged / scans) * 100}%` }} />}
                    </span>
                  </span>
                  <span className="sr-only">{flagged} needed a closer look</span>
                  <time dateTime={date} className="text-mute">
                    {day.toLocaleDateString(undefined, { weekday: 'short' })}
                  </time>
                </li>
              );
            })}
          </ol>
        </section>
        <section>
          <h3 className="text-base font-semibold tracking-[-0.02em]">What raised concern</h3>
          <p className="text-mute">Findings of medium severity or higher, by check</p>
          {sources.length ? (
            <ul className="mt-3 divide-y divide-line">
              {sources.map(([type, count]) => (
                <li key={type} className="flex justify-between gap-4 py-2">
                  <span>{FOUND_BY[type] ?? type}</span>
                  <span className="text-ink tabular-nums">{count}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-4">No check has raised concern so far.</p>
          )}
        </section>
      </div>
    </div>
  );
}
