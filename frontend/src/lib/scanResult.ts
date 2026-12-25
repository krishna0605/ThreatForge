/**
 * How the app words a scan result. The backend decides the score and the verdict, and stores
 * how every check ended. Nothing in the app works out a score of its own.
 */
import { plural } from './format';
import type { Check, Finding, ScanDetail } from './scans';

export type Verdict = 'clean' | 'suspicious' | 'malicious' | 'incomplete';
export type CheckState = 'clear' | 'found' | 'not_needed' | 'off' | 'failed';
export type Tone = 'good' | 'warning' | 'bad' | 'neutral';

export interface RatedScan {
  status?: string;
  score?: number | null;
  verdict?: Verdict | null;
}

const VERDICTS: Record<Verdict, { label: string; tone: Tone }> = {
  clean: { label: 'Clean', tone: 'good' },
  suspicious: { label: 'Suspicious', tone: 'warning' },
  malicious: { label: 'Malicious', tone: 'bad' },
  incomplete: { label: 'Incomplete', tone: 'warning' },
};

const STATES: Record<CheckState, { label: string; tone: Tone }> = {
  clear: { label: 'Nothing found', tone: 'good' },
  found: { label: 'Found something', tone: 'bad' },
  not_needed: { label: 'Not needed', tone: 'neutral' },
  off: { label: 'Switched off', tone: 'neutral' },
  failed: { label: 'Could not run', tone: 'warning' },
};

/** Where each score range starts. The same numbers as in the backend. */
export const SCORE_RANGES = [
  { from: 0, to: 29, label: 'Clean' },
  { from: 30, to: 79, label: 'Suspicious' },
  { from: 80, to: 100, label: 'Malicious' },
];

const CHECK_OF: Record<string, string> = {
  entropy: 'entropy',
  pe_header: 'program',
  yara: 'rules',
  malware: 'malware',
  steganography: 'hidden_data',
  network: 'network',
  strings: 'strings',
};
const SERIOUS = ['critical', 'high', 'medium'];

export function describeResult(scan: RatedScan) {
  const score = scan.score ?? null;
  if (scan.verdict) {
    return { ...VERDICTS[scan.verdict], score, scoreText: score === null ? 'No score' : `${score}/100` };
  }
  const label =
    scan.status === 'queued' || scan.status === 'running' ? 'Scanning' : scan.status === 'failed' ? 'Failed' : 'Not rated';
  return { label, tone: 'neutral' as Tone, score: null, scoreText: 'No score' };
}

/** The score to show. An incomplete scan has none: a low number would read as clean. */
export const shownScore = (scan: RatedScan) => (scan.verdict && scan.verdict !== 'incomplete' ? (scan.score ?? null) : null);

export const isSerious = (finding: Pick<Finding, 'severity'>) => SERIOUS.includes(finding.severity);

/** The findings that belong to one check. */
export const findingsOf = (scan: Pick<ScanDetail, 'findings'>, checkId: string) =>
  scan.findings.filter((finding) => (finding.check ?? CHECK_OF[finding.finding_type]) === checkId);

/** Attack techniques to read about. The words of a small note alone are no reason to name one. */
export const techniquesOf = (scan: Pick<ScanDetail, 'findings' | 'research_evidence'>) =>
  scan.findings.some(isSerious) ? (scan.research_evidence?.mitre_attack ?? []) : [];

/** Signatures and public lists have an answer that says more than "Nothing found". */
function describeAnswer({ id, result }: Pick<Check, 'id' | 'result'>): { label: string; tone: Tone } | undefined {
  if (id === 'signature' && result) {
    if (result.state === 'genuine') return { label: 'Genuine', tone: 'good' };
    return { label: result.state === 'none' ? 'Not signed' : 'Not confirmed', tone: 'neutral' };
  }
  if (id === 'known_files' && result) return result.software ? { label: 'Known software', tone: 'good' } : { label: 'Not listed', tone: 'neutral' };
}

/** How a check ended. Things that ordinary files have too are noted without raising an alarm. */
export function describeState(check: Pick<Check, 'id' | 'state' | 'result'>, scan: Pick<ScanDetail, 'findings'>) {
  if (check.state === 'found') {
    const found = findingsOf(scan, check.id);
    if (found.length && !found.some(isSerious)) return { label: plural(found.length, 'small sign'), tone: 'neutral' as Tone };
    if (found.length) return { label: plural(found.length, 'finding'), tone: 'bad' as Tone };
  }
  return (check.state === 'clear' && describeAnswer(check)) || STATES[check.state];
}

/** The answer of a finished scan in plain words, and what to do about it. */
export function explain(scan: ScanDetail): { title: string; text: string; next: string } {
  const failed = scan.checks.filter((check) => check.state === 'failed');
  const serious = scan.findings.filter(isSerious);
  const small = scan.findings.length - serious.length;
  const missing = failed.length
    ? ` ${failed.length === 1 ? 'One check' : `${failed.length} checks`} could not run, so there may be more.`
    : '';

  switch (scan.verdict) {
    case 'malicious':
      return {
        title: 'Treat this file as harmful',
        text: `The checks found strong signs of harm.${missing}`,
        next: 'Do not open it. Keep it away from other files, and find out where it came from and who else has it.',
      };
    case 'suspicious':
      return {
        title: 'Take a closer look before you use this file',
        text: `${serious.length === 1 ? 'One finding needs' : `${serious.length} findings need`} an explanation.${missing}`,
        next: serious[0]?.remediation || 'Do not open it until you know where it comes from.',
      };
    case 'incomplete':
      return {
        title: 'The scan could not finish every check',
        text: `Nothing serious was found, but ${failed.length === 1 ? 'one check' : `${failed.length} checks`} could not run. That is not enough to call the file clean.`,
        next: failed[0]?.reason || 'Scan the file again in a few minutes.',
      };
    case 'clean':
      return {
        title: 'Nothing harmful found',
        text: small
          ? `${small === 1 ? 'One small sign was' : `${small} small signs were`} noted. Ordinary files have those too.`
          : 'Every check that applies to this file came back clear.',
        next: 'There is nothing you need to do. No scan can rule out every threat, so stay careful with files from people you do not know.',
      };
    default:
      return scan.status === 'failed'
        ? {
            title: 'This scan stopped before it finished',
            text: 'There is no result for this file.',
            next: scan.can_retry ? 'Run it again.' : 'Upload the file again.',
          }
        : {
            title: 'This scan has no rating',
            text: 'It is from before ThreatForge kept a result for every check.',
            next: 'Scan the file again to get a full result.',
          };
  }
}

export const toneText: Record<Tone, string> = {
  good: 'text-good',
  warning: 'text-caution',
  bad: 'text-danger',
  neutral: 'text-mute',
};
export const toneFill: Record<Tone, string> = {
  good: 'bg-good-soft',
  warning: 'bg-caution-soft',
  bad: 'bg-danger-soft',
  neutral: 'bg-soft',
};
