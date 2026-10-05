import { describeCheck, toneText, type RatedScan } from '@/lib/scanResult';

/** Stands where a check has nothing to list, and says whether it ran at all. */
export function CheckNote({ scan, id }: { scan: RatedScan; id: string }) {
  const { text, tone } = describeCheck(scan, id);
  return <p className={`py-3 font-mono text-sm ${toneText[tone]}`}>{text}</p>;
}
