import type { ReactNode } from 'react';
import { textOf, type SearchEntry } from '../search';
import { TOPICS, type Section } from '../topics';
import type { PartId } from './scene';

export const VIEWS = ['purpose', 'stack', 'security'] as const;
export type View = (typeof VIEWS)[number];
export const VIEW_NAMES: Record<View, string> = { purpose: 'What it does', stack: 'Tech stack', security: 'Security' };

export interface Part {
  id: PartId;
  name: string;
  /** One short line per view, shown on the map. */
  short: Record<View, string>;
  purpose: string[];
  stack: [string, string][];
  security: [string, string][];
  more: Section[];
}

const section = (slug: string, id: string): Section => {
  const found = TOPICS.find((topic) => topic.slug === slug)?.sections.find((item) => item.id === id);
  if (!found) throw new Error(`No section ${slug}/${id}`);
  return found;
};

export const PARTS: Part[] = [
  {
    id: 'website',
    name: 'Website',
    short: { purpose: 'Upload and read', stack: 'Next.js, React', security: 'HTTPS only' },
    purpose: [
      'You choose a file and the checks to run. The website hands both to the API.',
      'It then asks for progress until the scan is done and shows the report. You can leave the page in the meantime.',
    ],
    stack: [
      ['Next.js and React', 'Pages and everything you click on'],
      ['Tailwind CSS', 'Colours, type and spacing'],
      ['TanStack Query', 'Loads scans and keeps the lists fresh'],
      ['CodeMirror', 'The editor for YARA rules'],
    ],
    security: [
      ['HTTPS only', 'Browsers are told never to open the site over an open connection.'],
      ['No embedding', 'Other sites cannot load ThreatForge inside their own pages.'],
      ['Fewer rights', 'Camera, microphone and location are switched off for the whole site.'],
      ['Automatic sign-out', 'You can turn it on in settings for shared computers.'],
    ],
    more: [],
  },
  {
    id: 'api',
    name: 'API',
    short: { purpose: 'Checks and records', stack: 'Flask, Gunicorn', security: 'Sign-in and limits' },
    purpose: [
      'The API checks who is asking, the type of the file and its size. Then it records the scan and puts it in the queue.',
      'It answers with a scan number before any analysis starts, so the website never has to wait for a scan.',
    ],
    stack: [
      ['Flask', 'Accounts, scans, reports and rules'],
      ['Gunicorn', 'Runs several copies side by side'],
      ['Pydantic', 'Checks the shape of the data'],
      ['Prometheus', 'Collects measurements, and Grafana draws them'],
    ],
    security: [
      ['Sessions', 'Access lasts 1 hour and renews for up to 30 days.'],
      ['Second step', 'Codes from an authenticator app, with 10 recovery codes that each work once.'],
      ['Limits', '100 requests a minute, and 10 attempts to sign in.'],
      ['API keys', 'Only a fingerprint of each key is stored, never the key.'],
    ],
    more: [section('api', 'sign-in'), section('api', 'start-a-scan'), section('api', 'endpoints'), section('api', 'status-codes'), section('architecture', 'health'), section('security', 'shared-reports')],
  },
  {
    id: 'queue',
    name: 'Queue',
    short: { purpose: 'Holds waiting scans', stack: 'Redis', security: 'No files inside' },
    purpose: [
      'Scans wait here until the worker is free. The one that arrived first goes first.',
      'Because of the queue, many uploads at once make scans wait longer, but they do not slow down the website.',
    ],
    stack: [
      ['Redis', 'Keeps the list of waiting scans, even when the API restarts'],
      ['Memory', 'Used when there is no Redis. The list is then lost on a restart'],
    ],
    security: [
      ['No files inside', 'An entry says which scan to run and where its file is, not what the file contains.'],
      ['Nothing waits forever', 'A scan that is not done after 30 minutes is marked as failed.'],
    ],
    more: [section('architecture', 'delays')],
  },
  {
    id: 'worker',
    name: 'Worker',
    short: { purpose: 'Runs the checks', stack: 'Python, YARA', security: 'Never runs a file' },
    purpose: [
      'The worker takes the next scan and runs every check that fits the file. For predictions it asks the models.',
      'It adds the findings up to a score from 0 to 100 and saves them for your report.',
    ],
    stack: [
      ['Python', 'Runs in the background, next to the API'],
      ['YARA', 'Looks for known patterns in the file'],
      ['pefile', 'Reads the structure of Windows programs'],
      ['osslsigncode', 'Checks who signed a Windows program'],
    ],
    security: [
      ['Never runs a file', 'Files are only read. Nothing inside them is started.'],
      ['Deletes uploads', 'The file goes when the scan ends. If a check failed and can be repeated, it stays for about an hour.'],
      ['Few rights', 'The service runs as an ordinary user, not as an administrator.'],
    ],
    more: [
      section('detection', 'checks'), section('detection', 'score'), section('detection', 'signatures'), section('detection', 'reading-results'),
      section('detection', 'mistakes'),
    ],
  },
  {
    id: 'models',
    name: 'Models',
    short: { purpose: 'Give a second opinion', stack: 'NumPy, FastAPI', security: 'Own access key' },
    purpose: [
      'Three small models look at programs, images and network captures. Each one returns a prediction and how sure it is.',
      'They run as their own service, so they can be updated without touching the website.',
    ],
    stack: [
      ['FastAPI', 'Takes a file and returns a prediction'],
      ['NumPy', 'Reads packets and walks through the decision trees of all three models'],
      ['Pillow', 'Turns pictures into numbers'],
    ],
    security: [
      ['Own access key', 'Only requests that carry the key of the service get an answer.'],
      ['Nothing is kept', 'A file only stays in memory while it is rated.'],
      ['Limits', 'Files of up to 50 MB and 100 requests a minute.'],
    ],
    more: [{ ...section('detection', 'models'), id: 'trust' }],
  },
  {
    id: 'database',
    name: 'Database',
    short: { purpose: 'Keeps the findings', stack: 'PostgreSQL', security: 'A rule on every table' },
    purpose: [
      'Accounts, scans, findings and rules are stored here. The uploaded file is not.',
      'That is why you can still open a report long after its file is gone.',
    ],
    stack: [
      ['PostgreSQL', 'Tables, relations and access rules'],
      ['Supabase', 'Hosts the database and the sign-in with Google'],
    ],
    security: [
      ['A rule on every table', 'The database itself checks that a record belongs to your account.'],
      ['Read only', 'A browser can never change a table. Changes go through the API.'],
      ['Encrypted secrets', 'The secrets behind two-factor codes are encrypted before they are stored.'],
    ],
    more: [section('database', 'records'), section('database', 'relations'), section('database', 'deleting')],
  },
];

export const START = TOPICS[0].sections;
export const ROADMAP = TOPICS.find(({ slug }) => slug === 'roadmap')!;

/** Everything on the page, in the order it is read. */
export const CHAPTERS: { id: string; name: string }[] = [
  { id: 'start', name: 'Start here' },
  ...PARTS.map(({ id, name }) => ({ id: id as string, name })),
  { id: 'roadmap', name: 'Roadmap' },
];

const entry = (href: string, topic: string, title: string, body: ReactNode): SearchEntry => ({
  href,
  topic,
  section: title,
  text: textOf(body).toLowerCase(),
});
export const PAGE_INDEX: SearchEntry[] = [
  ...START.map(({ id, title, body }) => entry(`#${id}`, 'Start here', title, body)),
  ...PARTS.flatMap(({ id, name, purpose, stack, security, more }) => [
    entry(`#${id}`, name, '', purpose.join(' ')),
    entry(`#${id}-stack`, name, VIEW_NAMES.stack, stack.flat().join(' ')),
    entry(`#${id}-security`, name, VIEW_NAMES.security, security.flat().join(' ')),
    ...more.map((item) => entry(`#${item.id}`, name, item.title, item.body)),
  ]),
  ...ROADMAP.sections.map(({ id, title, body }) => entry(`#${id}`, 'Roadmap', title, body)),
];
