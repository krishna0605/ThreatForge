/**
 * How the app words a scan result. The backend decides the score and the verdict, and stores
 * how every check ended. Nothing in the app works out a score of its own.
 */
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

export function describeState(state: CheckState) {
  return STATES[state];
}

/** What to say where a check has no findings. Only a check that ran may say that nothing was found. */
export function describeCheck(scan: RatedScan, id: string): { text: string; tone: Tone } {
  const check = scan.checks?.find((item) => item.id === id);
  if (!check) return { text: 'This scan has no record of this check', tone: 'neutral' };
  return { text: `${STATES[check.state].label}. ${check.reason}`, tone: STATES[check.state].tone };
}

export const toneText: Record<Tone, string> = {
  good: 'text-green-500',
  warning: 'text-yellow-500',
  bad: 'text-red-500',
  neutral: 'text-gray-500',
};

export const toneFill: Record<Tone, string> = {
  good: 'bg-green-500',
  warning: 'bg-yellow-500',
  bad: 'bg-red-500',
  neutral: 'bg-gray-400',
};
