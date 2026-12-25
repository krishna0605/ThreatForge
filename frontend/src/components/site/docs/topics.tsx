import { Facts } from '../Pieces';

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
  <pre tabIndex={0} className="overflow-x-auto rounded-xl border border-line bg-soft p-5 font-mono text-sm leading-6 text-ink">{children}</pre>
);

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
      {
        id: 'delays',
        title: 'When a scan is slow',
        body: (
          <p>
            A sleeping model service can keep a scan waiting. The page shows each check as soon as it is done, and
            finished reports stay available. If the server restarts in the middle of a scan, the scan starts again within
            a minute.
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
    slug: 'security',
    title: 'Security',
    lead: 'Every request is checked twice: who is asking, and whether the record belongs to them.',
    sections: [
      {
        id: 'signing-in',
        title: 'Signing in',
        body: (
          <Facts
            caption="Ways to sign in"
            head={['Way', 'What protects it']}
            rows={[
              ['Google', 'Google checks that it is you. A code from us is added only if you choose that in the settings'],
              ['Email and password', 'A code from an app on your phone, once you turn that on. Each code works once'],
              ['Recovery code', 'One of 10 codes for the day your phone is gone. Each works once'],
              ['New password by email', 'The link stops working after one use, and every device is signed out'],
            ]}
          />
        ),
      },
      {
        id: 'shared-reports',
        title: 'Saved and shared reports',
        body: (
          <>
            <p>
              A report can be saved as a PDF for reading, or as a JSON file for other programs. The PDF button stands next to every
              finished scan in the list, and several chosen scans go into one PDF.
            </p>
            <p>
              A shared link opens one report without an account and stops working after 7 days. Anyone with the link can read
              the report, so send it only to people who should see it.
            </p>
          </>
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
              ['File details', 'Type, size and fingerprint', 'A program has the name of a document or a picture'],
              ['Randomness', 'Entropy: how random the contents are, from 0 to 8', 'The value is above 7.5. This alone is only a note'],
              ['Digital signature', 'Who made a Windows program, and whether it was changed since', 'It was changed after signing, or the certificate had been withdrawn'],
              ['Known files', 'Public lists of published software and of known malware', 'A list names exactly this file as malware'],
              ['Program structure', 'Sections and borrowed functions of a Windows program', 'Its code is packed. Powerful functions are only a note'],
              ['Detection rules', 'Known patterns in the file', 'A rule that is switched on matches. Your own rules are named as yours'],
              ['Malware model', '1,237 values of a Windows program', 'The model rates it suspicious or malicious'],
              ['Hidden data', 'Lowest bits of the colors, and what follows the picture', 'Data is hidden in the colors or attached at the end'],
              ['Network traffic', 'Who contacted whom, how often and how fast', 'It shows a scan, a flood or password guessing'],
              ['Text inside the file', 'Web addresses, IP addresses and registry keys', 'It names a command line. This is only a note'],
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
              The worst finding sets the range, and how sure the check is sets the place in it. More findings add a
              little, but many small ones never make a file malicious. Every report lists these steps with their points.
            </p>
            <div className="mt-5 max-w-xl">
              <Facts
                caption="Range of the score for the worst finding"
                head={['Worst finding', 'Score', 'Result']}
                rows={[
                  ['None, a note or low', '0 to 29', 'Clean'],
                  ['Medium', '30 to 54', 'Suspicious'],
                  ['High', '55 to 79', 'Suspicious'],
                  ['Critical, or high from two checks', '80 to 100', 'Malicious'],
                ]}
              />
            </div>
            <p className="mt-5">
              Packed code counts once, even when two checks notice it. How much it counts depends on the other checks.
              With a genuine signature and a calm malware model it is a small sign, because honest makers pack their
              programs too. Without a signature it makes the file suspicious.
            </p>
            <p className="mt-4">If a check could not run, a file is called incomplete instead of clean.</p>
          </>
        ),
      },
      {
        id: 'reading-results',
        title: 'Reading a result',
        body: (
          <p>
            Look at the individual findings before the score. Packed code is common in installers. A rule match together
            with a warning from the malware model is stronger evidence than either one alone.
          </p>
        ),
      },
      {
        id: 'signatures',
        title: 'Signatures and public lists',
        body: (
          <>
            <p>
              A signature is genuine when an authority that Windows trusts confirms the maker, the file was not changed,
              and the certificate was not withdrawn before. That proves where the program comes from. It does not prove
              that the program is harmless, so all other checks still count.
            </p>
            <p className="mt-4">
              ThreatForge also asks the Windows package catalog and CIRCL hashlookup whether they know the file. It sends
              the checksum and uses the name the program gives itself. The file never leaves ThreatForge for this. Most
              files are on no list, and that says nothing against them. You can switch the check off for a scan.
            </p>
          </>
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
        title: 'How far to trust the models',
        body: (
          <>
            <p>
              The program model learned from half a million real programs, half of them malware. In a test with 200,000
              newer ones it found 93% of the malware and flagged 1% of the ordinary programs. The data is from 2018, so
              expect it to miss more of today&apos;s malware.
            </p>
            <p className="mt-4">
              The picture model finds 99% of the pictures in which at least a fifth of the room is used for hidden data.
              Short messages often stay unnoticed, and the colors of JPEG files cannot be checked. Attacks in network
              captures are recognized by counting, and a model compares them with recorded attacks. Slow attacks can be
              missed.
            </p>
            <p className="mt-4">
              For research, other models are tested on public data sets. On one split of CICIDS2017, a collection of
              recorded network traffic, XGBoost reached an F1 of 0.9973. The scanner does not use that model.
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
