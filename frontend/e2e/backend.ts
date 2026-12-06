/** Answers the requests of the app from sample data, and remembers changes for the length of one test. */
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { test as base, expect, type Page, type Route } from '@playwright/test';

type Row = Record<string, unknown> & { id: string };
type Answer = { status?: number; body: unknown };
type Call = { method: string; path: string; query: URLSearchParams; body: Record<string, unknown>; id: string };

const sample = () => JSON.parse(readFileSync(path.join(__dirname, 'data', 'answers.json'), 'utf8'));

export const PERSON = { id: 'person-1', email: 'asha@example.com', display_name: 'Asha Rao', role: 'user' };
export const PASSWORD = 'a password for tests';
export const CODE = '123456';
const SIGNED_IN = { access_token: 'access', refresh_token: 'refresh', user: PERSON };

const NOW = '2026-12-24T12:00:00Z';
const LATER = '2026-12-31T12:00:00Z';
const ok = (body: unknown, status = 200): Answer => ({ status, body });
const missing = ok({ error: 'Not found' }, 404);
const page = (total: number) => ({ page: 1, per_page: 20, total, pages: 1, has_next: false, has_prev: false });

export class Backend {
  private readonly data = sample();
  readonly scans: Row[] = this.data.scans;
  readonly rows: Row[] = this.data.rows;
  readonly rules: Row[] = this.data.rules;
  private links: Row[] = [];
  private keys: Row[] = [];
  private networks: Row[] = [];
  private asked = 0;
  /** The next sign-in asks for a code when this is on. */
  secondStep = false;
  /** Every request answers with this status when it is set. */
  broken: number | null = null;
  security = { session_timeout_enabled: false, session_timeout_minutes: 30, ip_whitelist_enabled: false, google_second_step: false };
  messages = {
    email_threat_alerts: true,
    email_scan_completions: false,
    push_critical_alerts: false,
    push_scan_updates: false,
    email_ready: true,
    push_key: null,
    push_on: false,
  };
  readonly unknown: string[] = [];

  /** The scan of this file, by name. */
  scan(filename: string) {
    return this.scans.find(({ files }) => (files as { filename: string }[])[0].filename === filename)!;
  }

  private list({ query }: Call, name: string) {
    const word = (query.get('q') ?? '').toLowerCase();
    const show = query.get('show');
    const rows = this.rows.filter(
      (row) =>
        String(row.filename).toLowerCase().includes(word) &&
        (!show || row.verdict === show || (show === 'to_review' && row.verdict !== 'clean' && !row.reviewed_at) || (show === 'reviewed' && row.reviewed_at)),
    );
    return ok({ [name]: rows, pagination: page(rows.length) });
  }

  private attacks(query: URLSearchParams) {
    const word = (query.get('q') ?? '').toLowerCase();
    const all = this.data.attacks as { entries: Row[] };
    const entries = all.entries.filter((one) => `${one.id} ${one.product} ${one.title}`.toLowerCase().includes(word) && (query.get('ransomware') !== 'true' || one.ransomware));
    return { ...all, entries, total: entries.length };
  }

  private upload() {
    const model = this.scan('packed_program.exe');
    const done = { ...model, id: 'scan-new' };
    this.scans.push(done);
    this.rows.unshift({ ...this.rows.find(({ id }) => id === model.id)!, id: 'scan-new' });
    this.asked = 0;
    return ok({ scan_id: 'scan-new' }, 202);
  }

  private read(id: string) {
    const scan = this.scans.find((one) => one.id === id);
    if (!scan) return missing;
    // A new scan runs for the first questions, like a real one.
    if (id === 'scan-new' && (this.asked += 1) <= 4) {
      const progress = (scan.checks as Row[]).map(({ id, name, state }, at) => ({ id, name, state: at < this.asked * 2 ? state : null }));
      return ok({ ...scan, status: 'running', score: null, verdict: null, findings: [], checks: [], progress, completed_at: null });
    }
    return ok(scan);
  }

  private saveRule({ id, body, method }: Call) {
    let rule = this.rules.find((one) => one.id === id);
    if (method === 'DELETE') {
      this.rules.splice(this.rules.indexOf(rule!), 1);
      return ok({ message: 'Rule deleted' });
    }
    if (rule) Object.assign(rule, body);
    else this.rules.push((rule = { ...body, id: 'rule-new', is_builtin: false, created_at: NOW, updated_at: null, description: null, rule_count: 1 }));
    return ok({ rule }, id ? 200 : 201);
  }

  private check({ body }: Call) {
    const lines = String(body.rule_content).split('\n');
    const wrong = lines.findIndex((line) => line.includes('$missing'));
    return ok({ valid: wrong < 0, errors: wrong < 0 ? [] : [{ line: wrong + 1, message: 'undefined string "$missing"' }], warnings: [], names: ['my_first_rule'] });
  }

  private readonly answers: [string, (call: Call) => Answer][] = [
    ['GET /health/live', () => ok({ status: 'ok' })],
    [
      'POST /auth/login',
      ({ body }) => {
        if (body.email !== PERSON.email || body.password !== PASSWORD) return ok({ message: 'Invalid email or password' }, 401);
        return ok({ data: this.secondStep ? { mfa_required: true, temp_token: 'half-way' } : SIGNED_IN });
      },
    ],
    ['POST /auth/mfa/verify-login', ({ body }) => (body.totp_code === CODE ? ok({ data: SIGNED_IN }) : ok({ message: 'Invalid code' }, 401))],
    ['POST /auth/refresh', () => ok({ data: { access_token: 'renewed' } })],
    ['POST /auth/logout', () => ok({ message: 'Signed out' })],
    ['POST /auth/signup', () => ok({ data: SIGNED_IN }, 201)],
    ['POST /auth/forgot-password', () => ok({ message: 'If this address has an account, an email is on its way.' })],
    ['POST /auth/google', () => ok({ data: this.secondStep && this.security.google_second_step ? { mfa_required: true, temp_token: 'half-way' } : SIGNED_IN })],
    ['POST /auth/reset-password', ({ body }) => (body.access_token === 'fresh' ? ok({ message: 'Password saved' }) : ok({ message: 'This link has expired.' }, 401))],
    ['GET /auth/me', () => ok({ data: { ...PERSON, mfa_enabled: this.secondStep, recovery_codes_left: this.secondStep ? 10 : 0, created_at: NOW } })],
    ['PUT /auth/me', ({ body }) => ok({ data: { ...PERSON, ...body, mfa_enabled: false, recovery_codes_left: 0, created_at: NOW } })],
    ['PUT /auth/change-password', ({ body }) => (body.current_password === PASSWORD ? ok({ signed_out: 1 }) : ok({ error: 'The current password is not right.' }, 400))],

    ['GET /dashboard/overview', () => ok(this.data.overview)],
    ['GET /scans', (call) => this.list(call, 'scans')],
    ['GET /reports', (call) => this.list(call, 'reports')],
    ['POST /scans', () => this.upload()],
    ['GET /scans/:id', ({ id }) => this.read(id)],
    ['GET /scans/:id/report', ({ id }) => ok({ report: { scan_id: id, summary: { verdict: 'suspicious' } } })],
    [
      'PUT /scans/:id/review',
      ({ id, body }) => {
        const review = { reviewed_at: body.reviewed ? NOW : null, review_note: body.note };
        Object.assign(this.scans.find((one) => one.id === id)!, review);
        return ok(review);
      },
    ],
    [
      'POST /reports/batch-delete',
      ({ body }) => {
        const doomed = body.ids as string[];
        this.rows.splice(0, this.rows.length, ...this.rows.filter(({ id }) => !doomed.includes(id)));
        return ok({ deleted: doomed.length });
      },
    ],
    ['GET /scans/:id/share', () => ok({ links: this.links })],
    [
      'POST /scans/:id/share',
      () => {
        const link = { id: `link-${this.links.length + 1}`, share_url: 'http://127.0.0.1:3211/report/shared-token', created_at: NOW, expires_at: LATER };
        this.links.push(link);
        return ok(link, 201);
      },
    ],
    [
      'DELETE /scans/:id/share/:link',
      () => {
        this.links = [];
        return ok({ message: 'Link turned off' });
      },
    ],
    ['GET /shared/:id', ({ id }) => (id === 'shared-token' ? ok({ ...this.scan('packed_program.exe'), shared_at: NOW, expires_at: LATER }) : ok({ error: 'This link has expired' }, 410))],

    ['GET /rules', () => ok({ rules: this.rules })],
    ['GET /rules/:id', ({ id }) => (this.rules.some((one) => one.id === id) ? ok({ rule: this.rules.find((one) => one.id === id) }) : missing)],
    ['POST /rules/validate', (call) => this.check(call)],
    ['POST /rules/test', () => ok({ matches: [{ rule_name: 'my_first_rule', places: [{ offset: 4, identifier: '$text', data: '6d6163726f' }] }] })],
    ['POST /rules', (call) => this.saveRule(call)],
    ['PUT /rules/:id', (call) => this.saveRule(call)],
    ['DELETE /rules/:id', (call) => this.saveRule(call)],

    ['GET /threats/attacks', ({ query }) => ok(this.attacks(query))],
    ['GET /threats/findings', () => ok(this.data.findings)],
    ['GET /threats/places', () => ok(this.data.places)],
    ['GET /research/datasets', () => ok(this.data.datasets)],
    ['GET /research/experiments', () => ok(this.data.experiments)],
    ['GET /research/results', () => ok(this.data.results)],
    ['GET /research/error-analysis', () => ok(this.data.mistakes)],
    ['GET /research/explainability', () => ok(this.data.samples)],
    ['GET /research/explainability/:id', () => ok(this.data.explanation)],

    ['GET /notifications/unread-count', () => ok({ count: 1 })],
    ['GET /notifications', () => ok({ notifications: [{ id: 'note-1', title: 'Scan finished', message: 'packed_program.exe is suspicious', type: 'scan_complete', is_read: false, created_at: NOW, metadata: {} }] })],
    ['PUT /notifications/read-all', () => ok({ message: 'Done' })],
    ['PUT /notifications/:id/read', () => ok({ message: 'Done' })],
    ['GET /notifications/preferences', () => ok(this.messages)],
    ['PUT /notifications/preferences', ({ body }) => ok(Object.assign(this.messages, body))],
    ['POST /notifications/test', () => ok({ sent: { email: true, push: false } })],

    ['GET /security/preferences', () => ok(this.security)],
    ['PUT /security/preferences', ({ body }) => ok(Object.assign(this.security, body))],
    [
      'GET /security/sessions',
      () =>
        ok({
          sessions: [
            { id: 'device-1', browser: 'Chrome 143', os: 'Windows', ip_address: '203.0.113.7', last_active_at: NOW, created_at: NOW, is_current: true },
            { id: 'device-2', browser: 'Safari 26', os: 'iOS', ip_address: '198.51.100.4', last_active_at: NOW, created_at: NOW, is_current: false },
          ],
        }),
    ],
    ['DELETE /security/sessions', () => ok({ signed_out: 1 })],
    ['DELETE /security/sessions/:id', () => ok({ message: 'Signed out' })],
    ['GET /security/allowlist', () => ok({ enabled: this.security.ip_whitelist_enabled, entries: this.networks, your_address: '203.0.113.7', covers_you: this.networks.length > 0 })],
    [
      'POST /security/allowlist',
      ({ body }) => {
        this.networks.push({ id: 'network-1', cidr_range: body.network, label: body.label, created_at: NOW });
        return ok({ message: 'Added' }, 201);
      },
    ],
    [
      'GET /security/activity',
      () =>
        ok({
          entries: [
            { id: 'entry-1', action: 'login', resource_type: 'user', resource_id: null, details: {}, ip_address: '203.0.113.7', created_at: NOW },
            { id: 'entry-2', action: 'scan_created', resource_type: 'scan', resource_id: this.scans[0].id, details: { filename: 'report.docx' }, ip_address: '203.0.113.7', created_at: NOW },
          ],
          next: null,
        }),
    ],

    ['GET /api-keys', () => ok({ keys: this.keys, most: 10 })],
    [
      'POST /api-keys',
      ({ body }) => {
        const key = { id: 'key-1', label: body.label, key_prefix: 'tf_test1', created_at: NOW, last_used_at: null, expires_at: LATER };
        this.keys.push(key);
        return ok({ key: { ...key, secret: 'tf_test1_only_for_tests' } }, 201);
      },
    ],
    [
      'DELETE /api-keys/:id',
      () => {
        this.keys = [];
        return ok({ message: 'Deleted' });
      },
    ],
  ];

  answer(method: string, address: string, body: Record<string, unknown>): Answer {
    const { pathname, searchParams } = new URL(address);
    const asked = pathname.replace(/^\/api(\/proxy)?/, '');
    if (this.broken) return ok({ error: 'The server is not available' }, this.broken);
    for (const [pattern, reply] of this.answers) {
      const [verb, shape] = pattern.split(' ');
      const found = verb === method && new RegExp(`^${shape.replace(/:\w+/g, '([^/]+)')}$`).exec(asked);
      if (found) return reply({ method, path: asked, query: searchParams, body, id: decodeURIComponent(found[1] ?? '') });
    }
    this.unknown.push(`${method} ${asked}`);
    return missing;
  }
}

async function reply(route: Route, backend: Backend) {
  const request = route.request();
  let body = {};
  try {
    body = request.postDataJSON() ?? {};
  } catch {
    // Forms with files are not JSON.
  }
  const { status = 200, body: answer } = backend.answer(request.method(), request.url(), body);
  await route.fulfill({ status, json: answer });
}

/** Problems that a person would not see on the page but should not happen either. */
function watch(page: Page) {
  const problems: string[] = [];
  page.on('pageerror', (error) => problems.push(`error: ${error.message}`));
  page.on('console', (message) => {
    // Browsers also list every refused request, which some tests cause on purpose.
    // Firefox adds each font that it no longer needs because the person went on (NS_BINDING_ABORTED).
    if (message.type() === 'error' && !/Failed to load resource|download failed.*status=2152398850/.test(message.text())) problems.push(`console: ${message.text()}`);
  });
  return problems;
}

export const test = base.extend<{ backend: Backend }>({
  backend: [
    async ({ page, context }, use) => {
      const backend = new Backend();
      const problems = watch(page);
      await context.route(/\/api\//, (route) => reply(route, backend));
      await use(backend);
      expect(problems, 'errors in the browser').toEqual([]);
      expect(backend.unknown, 'requests without a sample answer').toEqual([]);
    },
    { auto: true },
  ],
});

/** Starts every test of a file as a person who is already signed in. */
export const signedIn = {
  storageState: {
    cookies: [],
    origins: [
      {
        origin: 'http://127.0.0.1:3211',
        localStorage: Object.entries({ access_token: 'access', refresh_token: 'refresh', user: JSON.stringify(PERSON), last_use: String(Date.now()) }).map(([name, value]) => ({ name, value })),
      },
    ],
  },
};

export { expect };
