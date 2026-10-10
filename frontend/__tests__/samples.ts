import type { Check, Finding, ScanDetail, ScanRow } from '@/lib/scans';

/** Ready-made scans for tests. Each test only names what matters to it. */
export const aCheck = (id: string, state: Check['state'] = 'clear', reason = 'Done.', result?: unknown): Check => ({
  id,
  name: id,
  state,
  reason,
  result,
});

export const aFinding = (changes: Partial<Finding> = {}): Finding => ({
  id: `finding-${changes.title ?? 1}`,
  finding_type: 'pe_header',
  severity: 'high',
  title: 'Packed code in section .text',
  description: 'The code is packed.',
  remediation: 'Unpack the program and scan the result.',
  confidence: null,
  details: {},
  ...changes,
});

export const aScan = (changes: Partial<ScanDetail> = {}): ScanDetail => ({
  id: 'scan-1',
  status: 'completed',
  score: 69,
  verdict: 'suspicious',
  complete: true,
  kind: 'program',
  kind_label: 'Program',
  threats_found: 1,
  duration_seconds: 2,
  created_at: '2026-12-24T10:00:00Z',
  completed_at: '2026-12-24T10:00:02Z',
  reviewed_at: null,
  review_note: null,
  checks: [aCheck('program', 'found', '7 sections, 0 libraries.')],
  findings: [aFinding()],
  files: [
    {
      id: 'file-1',
      filename: 'setup.exe',
      file_hash_sha256: 'ab'.repeat(32),
      mime_type: 'application/octet-stream',
      file_size: 665536,
      entropy: 7.9,
    },
  ],
  ...changes,
});

export const aRow = (changes: Partial<ScanRow> = {}): ScanRow => ({
  id: 'scan-1',
  status: 'completed',
  filename: 'setup.exe',
  file_size: 665536,
  score: 69,
  verdict: 'suspicious',
  threats_found: 1,
  duration_seconds: 2,
  created_at: '2026-12-24T10:00:00Z',
  completed_at: '2026-12-24T10:00:02Z',
  reviewed_at: null,
  ...changes,
});
