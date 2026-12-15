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
  expect(text).toContain('zip archive, 2.0 KB');
  expect(text).toContain('About 31% of the lowest bits look replaced');
});
