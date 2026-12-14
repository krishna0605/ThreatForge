import { functionsOf, SEVERITY_NAMES } from '@/lib/evidence';
import { isSerious } from '@/lib/scanResult';
import type { Finding } from '@/lib/scans';

const LOOKS: Record<Finding['severity'], string> = {
  critical: 'bg-danger-soft text-danger',
  high: 'bg-danger-soft text-danger',
  medium: 'bg-caution-soft text-caution',
  low: 'bg-soft text-body',
  info: 'bg-soft text-body',
};

export function SeverityTag({ severity }: { severity: Finding['severity'] }) {
  return (
    <span className={`inline-block rounded-md px-2 py-0.5 text-sm font-medium ${LOOKS[severity] ?? LOOKS.info}`}>
      {SEVERITY_NAMES[severity] ?? SEVERITY_NAMES.info}
    </span>
  );
}

/** The reasons for the score, worst first. */
export function Findings({ findings }: { findings: Finding[] }) {
  return (
    <ol className="divide-y divide-line">
      {findings.map((finding) => (
        <li key={finding.id} className="grid gap-x-6 gap-y-2 py-5 first:pt-0 last:pb-0 sm:grid-cols-[84px_1fr] print:break-inside-avoid">
          <div>
            <SeverityTag severity={finding.severity} />
          </div>
          <div className="min-w-0">
            <h3 className="font-medium [overflow-wrap:anywhere]">{finding.title}</h3>
            {finding.description && <p className="mt-1 max-w-[68ch]">{finding.description}</p>}
            {functionsOf(finding).map(([library, functions]) => (
              <p key={library} className="mt-2 max-w-[68ch] [overflow-wrap:anywhere]">
                {library && <span className="text-mute">{library}: </span>}
                <span className="font-mono text-[0.8125rem] text-ink">{functions.join(', ')}</span>
              </p>
            ))}
            {finding.remediation && isSerious(finding) && (
              <p className="mt-2 max-w-[68ch]">
                <span className="font-medium text-ink">What to do: </span>
                {finding.remediation}
              </p>
            )}
          </div>
        </li>
      ))}
    </ol>
  );
}
