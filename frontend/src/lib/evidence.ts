/**
 * Reads what the checks stored. The scan page, the report and the saved PDF take their words and
 * values from here, so all three say the same.
 */
import { dayDate, fullDate } from './format';
import { isSerious, shownScore } from './scanResult';
import type { Check, Finding, MatchedPlace, ScanDetail, ScorePart, Severity } from './scans';

export const SEVERITY_NAMES: Record<Severity, string> = {
  critical: 'Critical', high: 'High', medium: 'Medium', low: 'Low', info: 'Note',
};

/** The points a finding can give. The same numbers as in the backend. */
export const SEVERITY_POINTS: [Severity, number, number][] = [
  ['critical', 80, 100],
  ['high', 55, 79],
  ['medium', 30, 54],
  ['low', 5, 29],
  ['info', 0, 4],
];

export const MODEL_WORDS: Record<string, string> = { safe: 'No concern', suspicious: 'Suspicious', malicious: 'Malicious' };

export const PATTERNS: Record<string, string> = {
  port_scan: 'Port scan', address_scan: 'Search for computers', flood: 'Flood of traffic', password_guessing: 'Password guessing',
};

export const PORTS: Record<string, string> = {
  20: 'File transfer', 21: 'File transfer', 22: 'Remote login', 23: 'Remote login, not encrypted', 25: 'Email', 53: 'Website names',
  80: 'Web', 123: 'Clock', 139: 'Windows sharing', 443: 'Web, encrypted', 445: 'Windows sharing', 3389: 'Remote desktop', 8080: 'Web',
};

export const TEXT_GROUPS = [
  ['commands', 'Commands'],
  ['registry_keys', 'Registry paths'],
  ['urls', 'Web addresses'],
  ['ips', 'IP addresses'],
  ['emails', 'Email addresses'],
  ['suspicious_strings', 'Lines they were found in'],
];

const ORDER = ['malware', 'signature', 'known_files', 'rules', 'entropy', 'program', 'hidden_data', 'network', 'strings'];

/** Every check with a page of its own, in the order of the scan page. */
export const checksInOrder = (scan: Pick<ScanDetail, 'checks'>) =>
  ORDER.map((id) => scan.checks.find((check) => check.id === id)).filter((check): check is Check => !!check);

export const busiest = (counts: Record<string, number> = {}) => Object.entries(counts).sort(([, a], [, b]) => b - a);

/** The backend keeps at most this many hex digits of a match. */
const MOST_DIGITS = 100;

/** What a rule matched, as text where it is text. It is stored as bytes, because rules look for both. */
export function matchedText(place: MatchedPlace | string): string {
  if (typeof place === 'string') return place;
  const bytes = (place.data.match(/../g) ?? []).map((pair) => parseInt(pair, 16));
  // Windows stores text with two bytes for each letter.
  const wide = bytes.length > 3 && bytes.every((byte, i) => (i % 2 ? byte === 0 : byte !== 0));
  const letters = wide ? bytes.filter((_, i) => i % 2 === 0) : bytes;
  const text = letters.every((byte) => byte >= 32 && byte < 127)
    ? String.fromCharCode(...letters)
    : bytes.map((byte) => byte.toString(16).padStart(2, '0')).join(' ').toUpperCase();
  return place.data.length >= MOST_DIGITS ? `${text} …` : text;
}

/** Everything a rule matched, each text once, with the places where it is in the file. */
export function matchesOf(rule: { matched_strings?: (MatchedPlace | string)[] | null }): [text: string, places: string][] {
  const places = new Map<string, number[]>();
  for (const place of rule.matched_strings ?? []) {
    const text = matchedText(place);
    const found = places.get(text) ?? [];
    if (typeof place !== 'string' && typeof place.offset === 'number') found.push(place.offset);
    places.set(text, found);
  }
  return [...places].map(([text, found]) => [
    text,
    found.length
      ? `Byte ${found.slice(0, 3).map((at) => at.toLocaleString()).join(', ')}${found.length > 3 ? ` and ${found.length - 3} more` : ''}`
      : '',
  ]);
}

/** The Windows functions a finding names, by library. */
export function functionsOf(finding: Pick<Finding, 'details'>): [library: string, functions: string[]][] {
  const named = finding.details?.suspicious_apis;
  const libraries = new Map<string, string[]>();
  for (const one of Array.isArray(named) ? named.map(String) : []) {
    const [library, name] = one.includes('::') ? one.split('::') : ['', one];
    libraries.set(library, [...(libraries.get(library) ?? []), name]);
  }
  return [...libraries];
}

/** How evenly the bytes are spread. Older scans only stored it with the file. */
export function randomnessOf(scan: Pick<ScanDetail, 'files' | 'checks'>): string {
  const value = scan.files[0]?.entropy;
  if (value === null || value === undefined) return '';
  const high = scan.checks.some(({ id, state }) => id === 'entropy' && state === 'found');
  return `${Number(value).toFixed(2)} of 8${high ? ', unusually high' : ''}`;
}

export interface ScoreStep {
  text: string;
  points: number;
}

function wordsOf(part: ScorePart): string {
  switch (part.kind) {
    case 'worst':
      return `The worst finding is "${part.title}". It is rated ${SEVERITY_NAMES[part.severity]}, and that starts at ${part.points} points.`;
    case 'sure':
      return part.measured
        ? `The check is ${Math.round(part.share * 100)}% sure of it, which decides the place in the range.`
        : 'This check cannot say how sure it is, so it counts as half sure.';
    case 'more':
      return part.count === 1 ? 'One more serious finding adds 2 points.' : `${part.count} more serious findings add 2 points each.`;
    case 'limit':
      return `Findings of this kind never give more than ${part.limit} points.`;
    case 'two_checks':
      return `Two different checks found something rated High. Together they start at ${part.points} points.`;
  }
}

/** How the score adds up, and what else there is to say about it. */
export function scoreSteps(scan: ScanDetail): { steps: ScoreStep[]; note?: string } {
  const [worst] = scan.findings;
  if (shownScore(scan) === null) return { steps: [] };
  if (!worst) return { steps: [], note: 'No finding means 0 points.' };
  if (!scan.score_parts?.length) {
    const [, from, to] = SEVERITY_POINTS.find(([severity]) => severity === worst.severity)!;
    return {
      steps: [],
      note: `The worst finding is "${worst.title}". It is rated ${SEVERITY_NAMES[worst.severity]}, which gives ${from} to ${to} points. This scan is from before the steps were stored. Scan the file again to see them.`,
    };
  }
  const small = isSerious(worst) && scan.findings.some((finding) => !isSerious(finding));
  return {
    steps: scan.score_parts.map((part) => ({ text: wordsOf(part), points: part.points })),
    note: small ? 'Small signs add nothing here, because ordinary files have them too.' : undefined,
  };
}

type Fact = [name: string, value: string | null];

/** A country in words. Certificates only name its two letters. */
function countryName(code?: string | null): string {
  if (!code || !/^[A-Z]{2}$/.test(code)) return '';
  return new Intl.DisplayNames(['en'], { type: 'region' }).of(code) ?? code;
}

/** What the signature of a program says. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export function signatureFacts(result: any): Fact[] {
  if (!result || result.state === 'none') return [];
  const { withdrawn_at: withdrawn, withdrawn_checked: asked } = result;
  return [
    ['Signed by', [result.signer, countryName(result.country)].filter(Boolean).join(', ')],
    ['Certificate from', result.authority],
    ['Signed on', result.signed_at ? fullDate(result.signed_at) : 'No confirmed time'],
    ['Certificate valid', result.valid_from && result.valid_until ? `${dayDate(result.valid_from)} to ${dayDate(result.valid_until)}` : null],
    ['Withdrawn', withdrawn ? `On ${dayDate(withdrawn)}` : asked === undefined ? null : asked ? 'No' : 'The authority did not answer'],
    ['Added after signing', result.not_covered ? `${result.not_covered.toLocaleString('en-US')} bytes` : null],
    ['Serial number', result.serial],
  ];
}

export const SIGNATURE_NOTE =
  'A genuine signature proves who made the program and that nobody changed it since. It does not prove that the program is harmless.';

/** What the public lists know about a file. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export function knownFileFacts(result: any): Fact[] {
  const { asked = [], software, malware, about = {} } = result ?? {};
  const joined = (...words: (string | null | undefined)[]) => words.filter(Boolean).join(' ');
  return [
    ['Lists asked', asked.join(', ')],
    ['Known software', software ? `${joined(software.name, software.version) || 'Yes'}, listed by ${software.list}` : 'Not listed'],
    ['Known malware', malware ? `Yes, listed by ${malware.list}${malware.reported_by ? `, reported by ${malware.reported_by}` : ''}${malware.published ? '. Also listed as published software' : ''}` : 'Not listed'],
    ['Calls itself', joined(about.ProductName, about.ProductVersion)],
    ['Names as its maker', about.CompanyName],
  ];
}

export const KNOWN_FILES_NOTE =
  'The lists are asked for the checksum, and the package catalog is searched for the name the program gives itself. The file is never sent. Most files are on no list.';

export interface Indicator {
  kind: string;
  value: string;
}

/** Values to search for in other tools, each once. */
export function indicatorsOf(scan: Pick<ScanDetail, 'files' | 'checks'>): Indicator[] {
  const result = (id: string) => scan.checks.find((check) => check.id === id)?.result ?? {};
  const [text, traffic] = [result('strings'), result('network')];
  const groups: [string, (string | null | undefined)[] | undefined][] = [
    ['SHA-256', [scan.files[0]?.file_hash_sha256]],
    ['File name', [scan.files[0]?.filename]],
    ['Web address', text.urls],
    ['IP address', text.ips],
    ['Attacking address', traffic.patterns?.flatMap(({ from }: { from?: string[] }) => from ?? [])],
    ['Website name', traffic.suspicious_dns],
    ['Email address', text.emails],
    ['Registry path', text.registry_keys],
  ];
  return groups.flatMap(([kind, values]) =>
    [...new Set(values ?? [])].filter((value): value is string => !!value).map((value) => ({ kind, value })),
  );
}

/** What the scan was asked to do and what it needed for that. */
export function recordOf(scan: ScanDetail): [string, string][] {
  const ran = scan.checks.filter(({ state }) => state === 'clear' || state === 'found');
  const versions = scan.checks.flatMap(({ name, result }) => (result?.model_version ? [`${name} ${result.model_version}`] : []));
  const rules = scan.checks.find(({ id }) => id === 'rules')?.result?.rules_used;
  return [
    ['Checks that ran', scan.checks.length ? `${ran.length} of ${scan.checks.length}` : ''],
    ['Findings', `${scan.findings.length}, of which ${scan.findings.filter(isSerious).length} serious`],
    ['Models', versions.join(', ')],
    ['Detection rules used', rules === undefined ? '' : String(rules)],
  ].filter((row): row is [string, string] => !!row[1]);
}
