import { scoreSteps } from '@/lib/evidence';
import { shownScore } from '@/lib/scanResult';
import type { ScanDetail } from '@/lib/scans';

/** Points with a sign, so that a step down reads as one. */
export const signed = (points: number) => (points < 0 ? `−${-points}` : `+${points}`);

/** The way from nothing to the score. */
export function ScoreSteps({ scan }: { scan: ScanDetail }) {
  const { steps, note } = scoreSteps(scan);
  return (
    <>
      {steps.length > 0 && (
        <table className="w-full">
          <caption className="sr-only">How the points add up</caption>
          <thead className="sr-only">
            <tr>
              <th scope="col">Step</th>
              <th scope="col">Points</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {steps.map(({ text, points }) => (
              <tr key={text}>
                <td className="py-2.5 pr-6 [overflow-wrap:anywhere]">{text}</td>
                <td className="py-2.5 text-right align-top text-ink tabular-nums">{signed(points)}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr className="border-t border-ink/25 font-medium text-ink">
              <th scope="row" className="py-2.5 text-left font-medium">Score</th>
              <td className="py-2.5 text-right tabular-nums">{shownScore(scan)}</td>
            </tr>
          </tfoot>
        </table>
      )}
      {note && <p className={`max-w-[68ch] ${steps.length ? 'mt-3' : ''}`}>{note}</p>}
    </>
  );
}
