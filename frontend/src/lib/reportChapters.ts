/** What every check stored, as plain tables for the saved PDF. The report page shows the same. */
import {
  busiest, KNOWN_FILES_NOTE, knownFileFacts, matchesOf, MODEL_WORDS, PATTERNS, PORTS, SEVERITY_NAMES, SIGNATURE_NOTE, signatureFacts, TEXT_GROUPS,
} from './evidence';
import { duration, fileSize } from './format';
import type { Check, Severity } from './scans';

export interface Table {
  title?: string;
  note?: string;
  head?: string[];
  rows: string[][];
  /** The width of every column but the last, in millimeters. */
  widths: number[];
  /** The columns that show text from the file. */
  code?: number[];
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Result = any;
type Fact = [string, unknown];

const MOST_ENTRIES = 100;
const share = (part: number) => `${Math.round(part * 100)}%`;
const count = (value?: number) => value?.toLocaleString('en-US');

const facts = (rows: Fact[]): Table => ({
  rows: rows.filter(([, value]) => value !== undefined && value !== null && value !== '').map(([name, value]) => [name, String(value)]),
  widths: [48],
});

function list(title: string, items: string[] | undefined, note?: string): Table[] {
  if (!items?.length) return [];
  const rows = items.slice(0, MOST_ENTRIES).map((item) => [item.trim()]);
  if (items.length > MOST_ENTRIES) rows.push([`and ${items.length - MOST_ENTRIES} more`]);
  return [{ title: `${title} (${items.length})`, note, rows, widths: [], code: [0] }];
}

const TABLES: Record<string, (result: Result) => Table[]> = {
  malware: ({ label, score, model_version, reasons = [], features }) => [
    facts([
      ['Answer', MODEL_WORDS[label] ?? label],
      ['Model score', `${Math.round(score)} of 100, suspicious from 50 and malicious from 80`],
      ['Model version', model_version],
      ['Windows functions', typeof features?.functions === 'number' ? `${count(features.functions)} from ${features.libraries} libraries` : null],
      ['What raised the score', reasons.join('\n')],
    ]),
  ],

  signature: (result) => (result.state === 'none' ? [] : [{ ...facts(signatureFacts(result)), note: SIGNATURE_NOTE }]),

  known_files: (result) => [{ ...facts(knownFileFacts(result)), note: KNOWN_FILES_NOTE }],

  rules: ({ rules_used, matches = [], unreadable_rules = [] }) => [
    facts([
      ['Rules used', rules_used],
      ['Rules matched', matches.length],
      ['Could not be read', unreadable_rules.join(', ')],
    ]),
    ...matches.map((match: Result): Table => {
      const found = matchesOf(match);
      const kind = [SEVERITY_NAMES[match.severity as Severity], match.category].filter(Boolean).join(', ');
      const about = [kind, match.description].filter(Boolean).join('. ');
      return found.length
        ? { title: match.rule_name, note: about, head: ['What matched', 'Where in the file'], rows: found, widths: [100], code: [0] }
        : { title: match.rule_name, note: `${about}. The rule matched the file as a whole.`, rows: [], widths: [] };
    }),
  ],

  entropy: ({ entropy, limit }) => [
    {
      ...facts([['Randomness', `${entropy.toFixed(2)} of 8`], ['Limit', limit]]),
      note: 'How evenly the byte values are spread. Text sits around 4 to 5. Compressed and encrypted data comes close to 8, which is normal for pictures, archives and modern documents, but unusual for a program.',
    },
  ],

  program: ({ is_pe, sections = [], imports = [], import_count, entry_point, image_base, dotnet }) =>
    is_pe
      ? [
          facts([
            ['Sections', sections.length],
            ['Libraries', imports.length],
            ['Functions used', import_count],
            ['Starts at', entry_point],
            ['Loaded at', image_base],
            ['Made with .NET', dotnet === undefined ? null : dotnet ? 'Yes' : 'No'],
          ]),
          {
            title: 'Sections',
            note: 'The parts of the program file. Code with a randomness above 7.2 is packed or encrypted.',
            head: ['Name', 'Size in the file', 'Size in memory', 'Randomness', 'Runs as code'],
            rows: sections.map(({ name, raw_size, virtual_size, entropy, executable }: Result) => [
              name || '(no name)', fileSize(raw_size), fileSize(virtual_size),
              `${entropy.toFixed(2)}${executable && entropy > 7.2 ? ', packed' : ''}`, executable ? 'Yes' : 'No',
            ]),
            widths: [34, 34, 34, 34],
            code: [0],
          },
          ...(imports.length
            ? [
                {
                  title: 'Libraries',
                  note: 'What the program borrows from Windows and other libraries. Up to 20 functions are listed for each.',
                  head: ['Library', 'Functions'],
                  rows: imports.map(({ dll, functions }: Result) => [dll, functions.join(', ')]),
                  widths: [48],
                  code: [1],
                },
              ]
            : []),
        ]
      : [],

  hidden_data: ({ has_hidden_data, features, attached, bits, model_version }) => [
    facts([
      ['Signs of hidden data', has_hidden_data ? 'Yes' : 'No'],
      ['Picture', features?.dimensions?.width && `${count(features.dimensions.width)} x ${count(features.dimensions.height)} pixels${features.format ? `, ${features.format}` : ''}`],
      ['After the picture', bits && (attached ? `${attached.kind}, ${fileSize(attached.size)}` : 'Nothing')],
      ['Lowest bits', bits?.checked ? `${Math.round(bits.score)} of 100, suspicious from 50` : bits && `Could not be checked. ${bits.reason}`],
      ['Look replaced', bits?.score >= 50 && bits.share ? `About ${share(bits.share)} of the lowest bits look replaced` : null],
      ['Model version', model_version],
    ]),
    ...(bits?.checked && bits.methods
      ? [
          {
            title: 'How much looks replaced, measured in three ways',
            head: ['Method', 'Bits that look replaced'],
            rows: Object.entries(bits.methods as Record<string, number>).map(([method, part]) => [method, share(part)]),
            widths: [70],
          },
        ]
      : []),
  ],

  network: (result) => {
    const top = (counts?: Record<string, number>, name = (key: string) => key) =>
      busiest(counts).slice(0, 6).map(([key, packets]) => `${name(key)}: ${count(packets)}`).join('\n');
    return [
      facts([
        ['Packets', count(result.packet_count)],
        ['Connections', count(result.unique_flows)],
        ['Length', result.seconds ? duration(result.seconds) : null],
        ['Average packet', result.avg_packet_size ? `${Math.round(result.avg_packet_size)} bytes` : null],
        ['Attacks', result.patterns ? result.patterns.length || 'None seen' : null],
        ['Unusual pattern', result.patterns ? null : result.is_anomalous ? 'Yes' : 'No'],
        ['Packets by protocol', top(result.protocols)],
        ['Packets by port', top(result.top_dst_ports, (port) => (PORTS[port] ? `${port}, ${PORTS[port]}` : port))],
        ['Packets sent by', top(result.top_src_ips)],
        ['Packets sent to', top(result.top_dst_ips)],
      ]),
      ...(result.patterns?.length
        ? [
            {
              title: 'Attacks in this traffic',
              note: 'Attacks are recognized by counting who contacts whom, how often and how fast. A model then compares the connections with recorded attacks.',
              head: ['Kind', 'What happened', 'Like recorded attacks'],
              rows: result.patterns.map(({ kind, title, attack_like }: Result) => [
                PATTERNS[kind] ?? 'Unusual traffic', title, typeof attack_like === 'number' ? share(attack_like) : 'Nothing to compare',
              ]),
              widths: [42, 88],
            },
          ]
        : []),
      ...list('Website names that look made up', result.suspicious_dns, 'Harmful programs often make up long random names to find their server.'),
      ...list('Website names that were looked up', result.dns_queries),
    ];
  },

  strings: (result) => {
    const rows = TEXT_GROUPS.flatMap(([key, title]) =>
      ((result[key] ?? []) as string[]).map((line, i, { length }) => [i ? '' : `${title} (${length})`, line.trim()]),
    );
    return [
      facts([['Pieces of text', count(result.total_strings)]]),
      ...(rows.length ? [{ head: ['Kind', 'Text'], rows, widths: [48], code: [1] }] : []),
    ];
  },
};

export const tablesOf = (check: Check): Table[] => (check.result && TABLES[check.id] ? TABLES[check.id](check.result) : []);
