/** @jest-environment node */
import { createReportPdf } from '@/lib/reportPdf';
import { aCheck, aFinding, aScan } from '../samples';

/** Every text of the document, in reading order. PDF writes them as (text) Tj. */
const textOf = (doc: { output: () => string }) =>
  [...doc.output().matchAll(/\(((?:\\.|[^\\)])*)\) Tj/g)].map(([, text]) => text.replace(/\\(.)/g, '$1'));

it('starts with the answer, then the reasons and every check', async () => {
  const scan = aScan({
    checks: [
      aCheck('Detection rules', 'clear', '0 of 21 rules matched.'),
      aCheck('strings', 'found', '12 pieces of text read.', { commands: ['powershell'], ips: ['10.0.0.7'] }),
    ],
  });
  const text = textOf(await createReportPdf([scan]));
  const order = ['Suspicious', 'setup.exe', 'Findings', 'Packed code in section .text', 'File', 'What was checked', 'strings', 'powershell', 'Indicators'];
  // The name of a check also stands in the table of all checks before its chapter.
  const places = order.map((part) => (part === 'strings' ? text.lastIndexOf(part) : text.indexOf(part)));
  expect(places).not.toContain(-1);
  expect(places).toEqual([...places].sort((a, b) => a - b));
  expect(text).toContain('69');
  expect(text).toContain('7.90 of 8');
  expect(text).toContain('scan-1');
  expect(text).toContain('ThreatForge, setup.exe');
  expect(text).not.toContain('[object Object]');
});

it('adds up the score and names the maker of a program', async () => {
  const text = textOf(await createReportPdf([aScan({
    score_parts: [{ kind: 'worst', points: 55, severity: 'high', title: 'Packed code' }, { kind: 'more', points: 16, count: 8 }, { kind: 'limit', points: -2, limit: 69 }],
    checks: [aCheck('signature', 'clear', 'Signed.', { state: 'genuine', signer: 'Example Ltd', country: 'IN' }), aCheck('known_files', 'clear', '', { asked: ['One'] })],
  })]));
  const at = text.indexOf('+55');
  expect(at).toBeGreaterThan(text.indexOf('How the score adds up'));
  expect(text.slice(at)).toEqual(expect.arrayContaining(['+16', '-2', 'Score', '69', 'Example Ltd, India', 'Lists asked']));
});

it('shows no score for an incomplete scan', async () => {
  const text = textOf(await createReportPdf([aScan({ score: 0, verdict: 'incomplete', findings: [] })]));
  expect(text).toContain('Incomplete');
  expect(text).not.toContain('of 100');
});

it('puts every scan on pages of its own', async () => {
  const many = Array.from({ length: 30 }, (_, i) => aFinding({ title: `Finding ${i}` }));
  const doc = await createReportPdf([aScan({ findings: many }), aScan()]);
  const text = textOf(doc);
  expect(doc.getNumberOfPages()).toBeGreaterThan(2);
  expect(text).toContain('Finding 29');
  expect(text.filter((part) => part.startsWith('Scan report,'))).toHaveLength(2);
});

it('replaces characters the built-in fonts cannot show', async () => {
  const scan = aScan({ files: [{ ...aScan().files[0], filename: 'r\u00e9sum\u00e9 \u201cfinal\u201d \u6587.pdf' }] });
  expect(textOf(await createReportPdf([scan])).join('\n')).toContain('"final" ?.pdf');
});

it('names attacks and what is hidden in a picture', async () => {
  const text = textOf(await createReportPdf([aScan({
    checks: [
      aCheck('network', 'found', '1,405 packets read.', {
        packet_count: 1405, unique_flows: 400, patterns: [{ kind: 'port_scan', from: ['203.0.113.66'], title: '203.0.113.66 tried 400 ports of 192.168.1.5' }],
      }),
      aCheck('hidden_data', 'found', 'There are signs of hidden data.', {
        attached: { kind: 'zip archive', size: 2048 }, bits: { score: 91, share: 0.31 },
      }),
    ],
  })])).join(' ');
  expect(text).toContain('203.0.113.66 tried 400 ports of 192.168.1.5');
  expect(text).toContain('Port scan');
  expect(text).toContain('zip archive, 2.0 KB');
  expect(text).toContain('About 31% of the lowest bits look replaced');
});

it('says what a rule matched, where, and which functions a program uses', async () => {
  const text = textOf(await createReportPdf([aScan({
    checks: [
      aCheck('rules', 'found', '1 of 6 rules matched.', {
        rules_used: 6,
        matches: [{ rule_name: 'injection', severity: 'high', matched_strings: [{ data: Buffer.from('CreateRemoteThread').toString('hex'), offset: 81674 }] }],
      }),
      aCheck('program', 'found', '1 section, 1 library.', {
        is_pe: true, import_count: 1, entry_point: '0x1000', imports: [{ dll: 'KERNEL32.dll', functions: ['VirtualAllocEx'] }],
        sections: [{ name: '.text', raw_size: 80384, virtual_size: 80000, entropy: 7.99, executable: true }],
      }),
      aCheck('malware', 'found', 'The model rates this program 76 of 100.', { score: 75.7, label: 'suspicious', reasons: ['It has no icon'] }),
    ],
    findings: [aFinding({ details: { suspicious_apis: ['KERNEL32.dll::VirtualAllocEx'] } })],
  })])).join('\n');
  for (const part of ['CreateRemoteThread', 'Byte 81,674', 'KERNEL32.dll: VirtualAllocEx', '7.99, packed', 'It has no icon']) {
    expect(text).toContain(part);
  }
});
