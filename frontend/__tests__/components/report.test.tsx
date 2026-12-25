import { screen, within } from '@testing-library/react';
import ReportDocument from '@/components/result/ReportDocument';
import { aCheck, aFinding, aScan } from '../samples';
import { show } from '../show';

const section = (name: string) => within(screen.getByRole('heading', { name, level: 2 }).closest('section')!);

it('gives every check a section of its own, also when it found nothing', () => {
  show(<ReportDocument scan={aScan({
    checks: [
      aCheck('strings', 'found', '12 pieces of text read.', { total_strings: 12, commands: ['powershell'], urls: ['https://example.test/a'] }),
      { ...aCheck('entropy', 'clear', 'Looks ordinary.', { entropy: 4.2, limit: 7.5 }), ms: 3 },
      aCheck('network', 'not_needed', 'Only for network captures.'),
    ],
    findings: [aFinding({ title: 'Commands in the text', finding_type: 'strings', severity: 'low' })],
  })} />);

  expect(section('entropy').getByText('4.20')).toBeInTheDocument();
  expect(section('network').getByText('Only for network captures.')).toBeInTheDocument();
  expect(section('strings').getByText('1 small sign')).toBeInTheDocument();
  expect(section('strings').getByText('powershell')).toBeInTheDocument();
  expect(section('Indicators').getByText('https://example.test/a')).toBeInTheDocument();
  expect(section('What was checked').getByText('3 ms')).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'entropy' })).toHaveAttribute('href', '#entropy');
});

it('names the functions a program uses and the text a rule matched', () => {
  show(<ReportDocument scan={aScan({
    checks: [aCheck('rules', 'found', '1 of 6 rules matched.', {
      rules_used: 6, matches: [{ rule_name: 'injection', severity: 'high', matched_strings: [{ data: Buffer.from('CreateRemoteThread').toString('hex'), offset: 81674 }] }],
    })],
    findings: [aFinding({ details: { suspicious_apis: ['KERNEL32.dll::VirtualAllocEx'] } })],
  })} />);

  expect(section('Findings').getByText('VirtualAllocEx')).toBeInTheDocument();
  expect(section('rules').getByText('CreateRemoteThread')).toBeInTheDocument();
  expect(section('rules').getByText('Byte 81,674')).toBeInTheDocument();
});

it('adds up the score and names the maker of a program', () => {
  show(<ReportDocument scan={aScan({
    score: 15, verdict: 'clean',
    score_parts: [{ kind: 'worst', points: 5, severity: 'low', title: 'Packed code' }, { kind: 'sure', points: 10, share: 0.4, measured: true }],
    checks: [
      aCheck('signature', 'clear', 'Signed by Example Ltd.', { state: 'genuine', signer: 'Example Ltd', country: 'IN' }),
      aCheck('known_files', 'clear', 'Not listed.', { asked: ['CIRCL hashlookup'] }),
    ],
    findings: [aFinding({ severity: 'low' })],
  })} />);

  const rows = section('How the score adds up').getAllByRole('row').map((row) => row.textContent);
  expect(rows.slice(1).map((row) => row?.match(/[+−]?\d+$/)?.[0])).toEqual(['+5', '+10', '15']);
  expect(section('signature').getByText('Example Ltd, India')).toBeInTheDocument();
  expect(section('signature').getByText('Genuine')).toBeInTheDocument();
  expect(section('known_files').getByText('CIRCL hashlookup')).toBeInTheDocument();
});

it('shows the details of a scan from an earlier version without inventing a score', () => {
  show(<ReportDocument scan={aScan({
    score: null, verdict: null, complete: null, kind: null, kind_label: null,
    checks: [
      aCheck('malware', 'found', 'Found by an earlier version of ThreatForge.', { score: 98.5, label: 'malicious' }),
      aCheck('rules', 'found', 'Found by an earlier version of ThreatForge.', { matches: [{ rule_name: 'suspicious_packer', severity: 'high', matched_strings: [] }] }),
    ],
    findings: [aFinding({ title: 'ML Detection', finding_type: 'malware', severity: 'critical' })],
  })} />);

  expect(screen.queryByRole('heading', { name: 'How the score adds up' })).not.toBeInTheDocument();
  expect(section('malware').getByText(/Scan the file again/)).toBeInTheDocument();
  expect(section('rules').getByText(/matched the file as a whole/)).toBeInTheDocument();
});
