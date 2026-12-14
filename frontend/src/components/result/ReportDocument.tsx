import { ExternalLink } from 'lucide-react';
import { Facts } from '@/components/site/Pieces';
import { Wordmark } from '@/components/site/Logo';
import { checksInOrder, indicatorsOf, recordOf, scoreReasons, SEVERITY_NAMES, SEVERITY_POINTS } from '@/lib/evidence';
import { fullDate } from '@/lib/format';
import { explain, findingsOf, techniquesOf } from '@/lib/scanResult';
import type { Check, ScanDetail } from '@/lib/scans';
import { CheckDetail } from './CheckDetail';
import { CheckState, CheckTable } from './Checks';
import { CopyButton, FactList, FileFacts } from './FileFacts';
import { Findings, SeverityTag } from './Findings';
import { ScoreScale, VerdictTag } from './Verdict';

export const REPORT_NOTE =
  'This report describes what automatic checks found in one file at one moment. It supports a decision, but it is not proof that the file is safe or harmful.';

/** A finished scan as one document, for reading, sharing and printing. */
export default function ReportDocument({ scan, children }: { scan: ScanDetail; children?: React.ReactNode }) {
  const { title, text, next } = explain(scan);
  const evidence = scan.checks.filter((check) => check.state === 'found' && check.id !== 'file' && check.result);
  const techniques = techniquesOf(scan);

  return (
    <article className="panel mx-auto max-w-[900px] px-6 py-8 sm:px-12 sm:py-12 print:max-w-none print:border-0 print:p-0 print:shadow-none">
      <header className="flex flex-wrap items-center justify-between gap-4 border-b border-line pb-6">
        <Wordmark small />
        <p className="text-mute">Scan report, {fullDate(scan.completed_at ?? scan.created_at)}</p>
      </header>

      <div className="grid gap-x-12 gap-y-8 py-8 sm:grid-cols-[minmax(0,1fr)_240px] print:grid-cols-[minmax(0,1fr)_220px]">
        <div>
          <VerdictTag scan={scan} />
          <h1 className="page-title mt-2 [overflow-wrap:anywhere]">{scan.files[0]?.filename ?? 'Unnamed file'}</h1>
          <p className="mt-3 text-base">
            <span className="font-medium text-ink">{title}.</span> {text}
          </p>
          <p className="mt-3 text-base">
            <span className="font-medium text-ink">What to do next: </span>
            {next}
          </p>
          {children}
        </div>
        <ScoreScale scan={scan} />
      </div>

      <Chapter title="Findings">
        {scan.findings.length ? <Findings findings={scan.findings} /> : <p>No check found anything that adds to the score.</p>}
      </Chapter>
      <Chapter title="File">
        <FileFacts scan={scan} />
      </Chapter>
      <Chapter title="What was checked">
        <CheckTable scan={scan} />
      </Chapter>
      {evidence.map((check) => (
        <Chapter key={check.id} title={check.name}>
          <CheckDetail check={check} limit={12} />
        </Chapter>
      ))}
      {techniques.length > 0 && (
        <Chapter title="Related attack techniques">
          <p className="mb-4">From the MITRE ATT&CK catalog, matched by the words in the findings. They show where to read more, not what the file did.</p>
          <ul className="divide-y divide-line">
            {techniques.map(({ technique_id, technique_name, tactic }) => (
              <li key={technique_id} className="grid grid-cols-[72px_1fr] gap-x-4 py-2 sm:grid-cols-[72px_1fr_1fr]">
                <span className="font-mono text-[0.875rem] text-ink">{technique_id}</span>
                <span className="text-ink">{technique_name}</span>
                <span className="text-mute max-sm:col-start-2">{tactic}</span>
              </li>
            ))}
          </ul>
        </Chapter>
      )}
      <p className="border-t border-line pt-6 text-sm text-mute">{REPORT_NOTE}</p>
    </article>
  );
}

function Chapter({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="border-t border-line py-8 print:py-5">
      <h2 className="heading mb-5 print:mb-3">{title}</h2>
      {children}
    </section>
  );
}
