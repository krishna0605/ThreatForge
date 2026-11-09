import { ArrowDown, ArrowRight, Database, FileSearch, Globe, ListOrdered, Server } from 'lucide-react';
import { Facts } from '../Pieces';
import { STACK } from './facts';

export interface Section {
  id: string;
  title: string;
  body: React.ReactNode;
}
export interface Topic {
  slug: string;
  title: string;
  lead: string;
  sections: Section[];
}

const Code = ({ children }: { children: React.ReactNode }) => (
  <code className="rounded-md bg-tint px-1.5 py-0.5 font-mono text-[0.875em] text-ink">{children}</code>
);
const Block = ({ children }: { children: string }) => (
  <pre className="overflow-x-auto rounded-xl border border-line bg-soft p-5 font-mono text-sm leading-6 text-ink">{children}</pre>
);

const ROUTE = [
  { icon: Globe, title: 'Website', body: 'You choose a file and start the scan' },
  { icon: Server, title: 'API', body: 'Checks who you are, records the scan and answers at once' },
  { icon: ListOrdered, title: 'Queue', body: 'Holds the scan until a worker is free' },
  { icon: FileSearch, title: 'Worker', body: 'Runs the checks and asks the models for a prediction' },
  { icon: Database, title: 'Database', body: 'Keeps the findings for your report' },
];

function ScanRoute() {
  return (
    <ol className="dots flex flex-col gap-2 rounded-2xl p-4 lg:flex-row lg:items-stretch lg:p-6">
      {ROUTE.map(({ icon: Icon, title, body }, i) => (
        <li key={title} className="flex flex-1 flex-col items-center gap-2 lg:flex-row">
          <div className="panel h-full w-full flex-1 p-4">
            <Icon size={20} strokeWidth={1.5} className="text-accent" />
            <p className="mt-3 font-medium text-ink">{title}</p>
            <p className="mt-1 text-sm leading-5">{body}</p>
          </div>
          {i < ROUTE.length - 1 && (
            <>
              <ArrowDown size={16} strokeWidth={1.75} aria-hidden className="text-accent lg:hidden" />
              <ArrowRight size={16} strokeWidth={1.75} aria-hidden className="hidden shrink-0 text-accent lg:block" />
            </>
          )}
        </li>
      ))}
    </ol>
  );
}

export const TOPICS: Topic[] = [
  {
    slug: 'overview',
    title: 'Overview',
    lead: 'ThreatForge scans programs and documents, images and network captures. Start with the kind of file you have.',
    sections: [
      {
        id: 'choose-a-scan',
        title: 'Choose a scan',
        body: (
          <Facts
            caption="Which scan to use for each kind of file"
            head={['You have', 'ThreatForge looks for', 'File types']}
            rows={[
              ['A program or document', 'Known malware patterns, packed code, risky functions', 'exe, dll, pdf, doc, docx, xls, xlsx, zip, js, ps1 and more'],
              ['An image', 'Signs of data hidden in the pixels', 'png, jpg, gif, bmp'],
              ['A network capture', 'Unusual traffic and suspicious domain lookups', 'pcap, pcapng'],
            ]}
          />
        ),
      },
      {
        id: 'first-scan',
        title: 'Run your first scan',
        body: (
          <ol className="list-decimal space-y-2 pl-5 marker:text-mute">
            <li>Create an account and open the dashboard.</li>
            <li>Upload a file of up to 50 MB and choose which checks to run.</li>
            <li>Wait for the status to change from queued to completed. You can leave the page in the meantime.</li>
            <li>Open the report and read the findings from the most severe down.</li>
          </ol>
        ),
      },
      {
        id: 'after-the-scan',
        title: 'After the scan',
        body: (
          <p>
            Compare the report with what else you know about the file before you act on it. A finding shows you where to
            look, and a clean report does not prove that a file is safe.
          </p>
        ),
      },
    ],
  },
  {
    slug: 'architecture',
    title: 'Architecture',
    lead: 'The website hands each scan to a queue. The work happens in the background, so the page stays responsive.',
    sections: [
      { id: 'scan-route', title: 'How a scan travels', body: <ScanRoute /> },
      {
        id: 'request',
        title: 'Accepting the file',
        body: (
          <p>
            The API checks your session, the file type and the size, then records the scan. It answers with status{' '}
            <Code>202</Code> and a scan number before any analysis starts. The website uses that number to ask for
            progress.
          </p>
        ),
      },
      {
        id: 'analysis',
        title: 'Running the checks',
        body: (
          <p>
            A background worker takes the next scan and runs the checks that fit the file. Predictions come from a separate
            model service, which can be updated or restarted without touching the website. The uploaded file is deleted when
            the scan ends.
          </p>
        ),
      },
      {
        id: 'delays',
        title: 'When a scan is slow',
        body: (
          <p>
            A busy or sleeping model service can keep a scan waiting. Reports that are already finished stay available. If
            the server restarts in the middle of a scan, that scan is marked as failed so it does not wait forever.
          </p>
        ),
      },
      {
        id: 'health',
        title: 'Service health',
        body: (
          <p>
            <Code>/api/health/live</Code> answers when the API is running. <Code>/api/health/ready</Code> also checks the
            database and the model service.
          </p>
        ),
      },
    ],
  },
  {
    slug: 'stack',
    title: 'Tech stack',
    lead: 'The website is written in TypeScript, the API and the model service in Python. Each one runs as its own service.',
    sections: [
      {
        id: 'parts',
        title: 'What each part uses',
        body: <Facts caption="Technology used in each part" head={['Part', 'Technology']} rows={STACK} />,
      },
      {
        id: 'why-python',
        title: 'Why two Python services',
        body: (
          <p>
            Flask handles accounts, scans and reports. FastAPI serves the models. Keeping them apart means the heavy model
            files load once, in a service that does nothing else.
          </p>
        ),
      },
      {
        id: 'monitoring',
        title: 'Monitoring',
        body: (
          <p>
            Each service can publish measurements for Prometheus, and Grafana draws them over time. OpenTelemetry tracing
            is available for following one request across services, and stays off unless you turn it on.
          </p>
        ),
      },
    ],
  },
  {
    slug: 'security',
    title: 'Security',
    lead: 'Every request is checked twice: who is asking, and whether the record belongs to them.',
    sections: [
      {
        id: 'signing-in',
        title: 'Signing in',
        body: (
          <Facts
            caption="How accounts are protected"
            head={['Protection', 'How it works']}
            rows={[
              ['Sign-in', 'Email and password, or a Google account'],
              ['Sessions', 'Access lasts 1 hour and renews for up to 30 days'],
              ['Two-factor codes', 'Any authenticator app, with 10 single-use recovery codes'],
              ['Repeated attempts', 'Sign-in is limited to 10 tries per minute'],
            ]}
          />
        ),
      },
      {
        id: 'permissions',
        title: 'Who can see what',
        body: (
          <p>
            An account is an analyst, a viewer or an administrator, and the role limits what it can do. The database
            applies its own rule to every row, so your scans and reports are tied to your account at both levels.
          </p>
        ),
      },
      {
        id: 'shared-reports',
        title: 'Shared reports',
        body: (
          <p>
            A shared link opens one report without an account and stops working after 7 days. Anyone with the link can read
            the report, so send it only to people who should see it.
          </p>
        ),
      },
      {
        id: 'uploads',
        title: 'Uploaded files',
        body: (
          <p>
            ThreatForge reads files and never runs them. Each upload is deleted after its scan, and only the findings are
            kept.
          </p>
        ),
      },
      {
        id: 'account-controls',
        title: 'Account controls',
        body: (
          <p>
            In settings you can turn on two-factor codes, change your password, see recent sign-ins and read the log of
            security events.
          </p>
        ),
      },
    ],
  },
  {
    slug: 'detection',
    title: 'Detection guide',
    lead: 'Each scan uses the checks that suit the file. The report lists what they found and adds a score from 0 to 100.',
    sections: [
      {
        id: 'checks',
        title: 'What each check does',
        body: (
          <Facts
            caption="Checks that run during a scan"
            head={['Check', 'What it looks at', 'Flags the file when']}
            rows={[
              ['Entropy', 'How random the contents are, from 0 to 8', 'The value is above 7.5, which suggests packing or encryption'],
              ['Program headers', 'Sections and imported functions of a Windows program', 'A section looks packed, or risky functions are imported'],
              ['YARA rules', 'Known patterns in the file', 'Any active rule matches'],
              ['Malware model', 'Features of the file', 'The model rates it suspicious or malicious'],
              ['Hidden data', 'Pixel statistics of an image', 'The pattern does not look natural'],
              ['Network traffic', 'Volume, ports, timing and domain lookups', 'Traffic is unusual, or a known bad address appears'],
              ['Text inside the file', 'Web addresses, IP addresses and registry keys', 'Something suspicious is found'],
            ]}
          />
        ),
      },
      {
        id: 'score',
        title: 'How the score is built',
        body: (
          <>
            <p>
              Every finding adds points for its severity, multiplied by how confident the check is. The total stops at 100.
            </p>
            <div className="mt-5 max-w-md">
              <Facts
                caption="Points per severity"
                head={['Severity', 'Points']}
                rows={[
                  ['Critical', 40],
                  ['High', 25],
                  ['Medium', 10],
                  ['Low', 3],
                ]}
              />
            </div>
          </>
        ),
      },
      {
        id: 'reading-results',
        title: 'Reading a result',
        body: (
          <p>
            Look at the individual findings before the score. High entropy alone is common in installers and compressed
            files. A rule match together with a model warning is stronger evidence than either one alone.
          </p>
        ),
      },
      {
        id: 'mistakes',
        title: 'Two kinds of mistake',
        body: (
          <p>
            A false positive flags something harmless. A false negative misses something dangerous. A stricter threshold
            trades one for the other, so no setting removes both.
          </p>
        ),
      },
      {
        id: 'models',
        title: 'How the models perform',
        body: (
          <>
            <Facts
              caption="Test results of the models in use"
              head={['Model', 'Accuracy', 'Precision', 'Recall', 'F1']}
              rows={[
                ['Malware, random forest', '0.92', '0.91', '0.87', '0.89'],
                ['Hidden data, logistic regression', '0.88', '0.86', '0.84', '0.85'],
              ]}
            />
            <p className="mt-5">
              Network traffic uses an isolation forest, which learns what normal looks like and has no matching score. In a
              separate experiment, XGBoost reached an F1 of 0.9973 on one split of the public CICIDS2017 traffic set. That
              result describes one dataset and that model is not part of the live scanner.
            </p>
          </>
        ),
      },
    ],
  },
  {
    slug: 'database',
    title: 'Database',
    lead: 'PostgreSQL connects accounts, scans and reports. Every table has its own access rule.',
    sections: [
      {
        id: 'records',
        title: 'What is stored',
        body: (
          <Facts
            caption="Groups of database tables"
            head={['Group', 'Tables']}
            rows={[
              ['Accounts', 'profiles, user_sessions, security_preferences, ip_whitelist, api_keys'],
              ['Scans', 'scans, scan_files, findings, shared_reports'],
              ['Rules', 'yara_rules, rule_matches'],
              ['Activity', 'activity_logs, audit_logs, notifications, notification_preferences'],
              ['Research', 'research_experiments, model_versions, model_outputs'],
            ].map(([group, tables]) => [group, <span key="t" className="font-mono text-sm">{tables}</span>])}
          />
        ),
      },
      {
        id: 'relations',
        title: 'How records connect',
        body: (
          <p>
            A scan belongs to one account and holds one or more files. Findings and rule matches point back to the scan,
            which is why a report can still be opened long after the uploaded file is gone.
          </p>
        ),
      },
      {
        id: 'deleting',
        title: 'Deleting data',
        body: <p>Deleting a scan also removes its files, findings and shared links.</p>,
      },
    ],
  },
  {
    slug: 'api',
    title: 'API reference',
    lead: 'The website uses this same REST API. Requests and answers are JSON, except for file uploads.',
    sections: [
      {
        id: 'sign-in',
        title: 'Sign in',
        body: (
          <>
            <p className="mb-4">
              Send your email and password, then pass the <Code>access_token</Code> you receive with every request.
            </p>
            <Block>{`curl -X POST $API/api/auth/login \\
  -H "Content-Type: application/json" \\
  -d '{"email": "you@example.com", "password": "..."}'`}</Block>
          </>
        ),
      },
      {
        id: 'start-a-scan',
        title: 'Start a scan',
        body: (
          <>
            <Block>{`curl -X POST $API/api/scans \\
  -H "Authorization: Bearer $TOKEN" \\
  -F "file=@sample.exe" \\
  -F "enable_yara=true"`}</Block>
            <p className="mt-4">
              The answer has a <Code>scan_id</Code>. Ask for <Code>/api/scans/{'{id}'}</Code> until its status is{' '}
              <Code>completed</Code>, then fetch the report.
            </p>
          </>
        ),
      },
      {
        id: 'endpoints',
        title: 'Main endpoints',
        body: (
          <Facts
            caption="Main API endpoints"
            head={['Method', 'Path', 'Purpose']}
            rows={[
              ['POST', '/api/auth/login', 'Sign in'],
              ['POST', '/api/auth/refresh', 'Renew access'],
              ['GET', '/api/auth/me', 'Current account'],
              ['POST', '/api/scans', 'Start a scan'],
              ['GET', '/api/scans', 'List scans'],
              ['GET', '/api/scans/{id}', 'Status and findings'],
              ['GET', '/api/scans/{id}/report', 'Full report'],
              ['POST', '/api/scans/{id}/share', 'Create a shared link'],
              ['POST', '/api/scans/{id}/retry', 'Run failed checks again'],
              ['PUT', '/api/scans/{id}/review', 'Mark as reviewed'],
              ['DELETE', '/api/scans/{id}', 'Delete a scan'],
              ['GET', '/api/reports', 'List reports'],
              ['GET', '/api/dashboard/overview', 'Counts and the last 7 days'],
              ['GET', '/api/rules', 'List YARA rules'],
              ['POST', '/api/rules', 'Add a rule'],
              ['POST', '/api/rules/validate', 'Check a rule before saving'],
              ['POST', '/api/rules/test', 'Try a rule on text or a file'],
              ['GET', '/api/threats/attacks', 'Weaknesses attackers use now'],
              ['GET', '/api/api-keys', 'List your API keys'],
            ].map(([method, path, purpose]) => [
              <span key="m" className="font-mono text-sm">{method}</span>,
              <span key="p" className="font-mono text-sm">{path}</span>,
              purpose,
            ])}
          />
        ),
      },
      {
        id: 'status-codes',
        title: 'Status codes',
        body: (
          <Facts
            caption="Common status codes"
            head={['Code', 'Meaning']}
            rows={[
              [202, 'The scan was accepted and is waiting'],
              [400, 'Something in the request is missing or not allowed'],
              [401, 'Sign in again'],
              [413, 'The file is larger than 50 MB'],
              [429, 'Too many requests. The usual limit is 100 per minute'],
            ]}
          />
        ),
      },
    ],
  },
  {
    slug: 'roadmap',
    title: 'Roadmap',
    lead: 'These are research directions. None of them is part of the scanner today.',
    sections: [
      {
        id: 'isolated-analysis',
        title: 'Isolated analysis',
        body: <p>Run a file in a sealed environment and add what it does to the report.</p>,
      },
      {
        id: 'graph-analysis',
        title: 'Links between scans',
        body: <p>Connect related files, addresses and network events across many reports to show a larger incident.</p>,
      },
      {
        id: 'federated-learning',
        title: 'Learning without sharing samples',
        body: <p>Train a model across several organizations while each one keeps its own files private.</p>,
      },
      {
        id: 'response',
        title: 'Response workflows',
        body: <p>Pass a reviewed finding to the tools a team already uses to respond to incidents.</p>,
      },
    ],
  },
];

/** Every word shown for a topic, so search covers tables as well as text. */
function textOf(node: unknown): string {
  if (typeof node === 'string' || typeof node === 'number') return `${node} `;
  if (Array.isArray(node)) return node.map(textOf).join('');
  if (node && typeof node === 'object' && 'props' in node) {
    return Object.entries(node.props as Record<string, unknown>)
      .map(([name, value]) => (name === 'className' ? '' : textOf(value)))
      .join('');
  }
  return '';
}

export interface SearchEntry {
  href: string;
  topic: string;
  section: string;
  text: string;
}

export const SEARCH_INDEX: SearchEntry[] = TOPICS.flatMap(({ slug, title, lead, sections }) => [
  { href: `/documentation/${slug}`, topic: title, section: '', text: lead.toLowerCase() },
  ...sections.map(({ id, title: section, body }) => ({
    href: `/documentation/${slug}#${id}`,
    topic: title,
    section,
    text: textOf(body).toLowerCase(),
  })),
]);
