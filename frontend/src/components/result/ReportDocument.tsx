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

      <nav aria-label="In this report" className="border-t border-line py-6 print:hidden">
        <ul className="gap-x-10 sm:columns-3">
          {chapters.map(({ id, title: name }) => (
            <li key={id} className="py-1">
              <a href={`#${id}`} className="link">
                {name}
              </a>
            </li>
          ))}
        </ul>
      </nav>

      {chapters.map(({ id, title: name, body }) => (
        <section key={id} id={id} className="scroll-mt-24 border-t border-line py-8 print:py-5">
          <h2 className="heading mb-5 print:mb-3">{name}</h2>
          {body}
        </section>
      ))}
      <p className="border-t border-line pt-6 text-sm text-mute">{REPORT_NOTE}</p>
    </article>
  );
}

const techniqueUrl = (id: string) => `https://attack.mitre.org/techniques/${id.replace('.', '/')}/`;

function Score({ scan, reasons }: { scan: ScanDetail; reasons: string[] }) {
  const worst = scan.findings[0]?.severity;
  return (
    <div className="grid gap-x-12 gap-y-6 sm:grid-cols-[1fr_240px]">
      <div className="max-w-[68ch] space-y-3">
        {reasons.map((reason) => (
          <p key={reason}>{reason}</p>
        ))}
      </div>
      <dl aria-label="Points for each severity" className="divide-y divide-line">
        {SEVERITY_POINTS.map(([severity, from, to]) => (
          <div key={severity} className={`flex justify-between gap-4 py-1.5 ${severity === worst ? 'font-medium text-ink' : 'text-mute'}`}>
            <dt>{SEVERITY_NAMES[severity]}</dt>
            <dd className="tabular-nums">
              {from} to {to}
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

/** One check with its findings and everything it stored, also when it found nothing. */
function OneCheck({ scan, check }: { scan: ScanDetail; check: Check }) {
  const findings = findingsOf(scan, check.id);
  return (
    <>
      <div className="flex flex-wrap items-center gap-x-5 gap-y-1">
        <CheckState check={check} scan={scan} />
        <p>{check.reason}</p>
      </div>
      {findings.length > 0 && (
        <ul className="mt-4 space-y-2">
          {findings.map((finding) => (
            <li key={finding.id} className="flex items-baseline gap-3">
              <SeverityTag severity={finding.severity} />
              <span className="min-w-0 text-ink [overflow-wrap:anywhere]">{finding.title}</span>
            </li>
          ))}
        </ul>
      )}
      {check.result && (
        <div className="mt-6 print:mt-4">
          <CheckDetail check={check} limit={MOST_ENTRIES} />
        </div>
      )}
    </>
  );
}
