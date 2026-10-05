import { describeState, toneText, type RatedScan } from '@/lib/scanResult';

/** How every check of a scan ended. */
export function CheckList({ scan }: { scan: RatedScan }) {
  if (!scan.checks?.length) {
    return <p className="font-mono text-[11px] text-gray-500">This scan is from before the result of every check was stored.</p>;
  }
  return (
    <ul className="space-y-2">
      {scan.checks.map((check) => (
        <li key={check.id} title={check.reason} className="flex items-center justify-between gap-3 font-mono text-[11px]">
          <span className="text-gray-500">{check.name}</span>
          <span className={`font-bold ${toneText[describeState(check.state).tone]}`}>{describeState(check.state).label}</span>
        </li>
      ))}
    </ul>
  );
}
