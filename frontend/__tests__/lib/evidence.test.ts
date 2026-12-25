import { functionsOf, indicatorsOf, knownFileFacts, matchedText, matchesOf, randomnessOf, scoreSteps, signatureFacts } from '@/lib/evidence';
import type { ScorePart } from '@/lib/scans';
import { aCheck, aFinding, aScan } from '../samples';

const hex = (text: string) => Buffer.from(text, 'latin1').toString('hex');

describe('what a rule matched', () => {
  it('is shown as text, also when Windows stored it with two bytes a letter', () => {
    expect(matchedText({ data: hex('cmd.exe /c') })).toBe('cmd.exe /c');
    expect(matchedText({ data: Buffer.from('CreateRemoteThread', 'utf16le').toString('hex') })).toBe('CreateRemoteThread');
    expect(matchedText('powershell')).toBe('powershell');
  });

  it('stays in bytes when it is no text', () => {
    expect(matchedText({ data: '4d5a9000' })).toBe('4D 5A 90 00');
  });

  it('says when only the beginning was kept', () => {
    expect(matchedText({ data: hex('a'.repeat(50)) })).toBe(`${'a'.repeat(50)} …`);
  });

  it('names every text once with its places', () => {
    const place = (offset: number) => ({ data: hex('UPX0'), offset });
    expect(matchesOf({ matched_strings: [place(488), place(900), place(1200), place(2000)] })).toEqual([['UPX0', 'Byte 488, 900, 1,200 and 1 more']]);
    expect(matchesOf({ matched_strings: null })).toEqual([]);
  });
});

it('sorts the named functions by library', () => {
  const details = { suspicious_apis: ['KERNEL32.dll::VirtualAllocEx', 'KERNEL32.dll::CreateRemoteThread', 'SHELL32.dll::ShellExecuteA'] };
  expect(functionsOf(aFinding({ details }))).toEqual([
    ['KERNEL32.dll', ['VirtualAllocEx', 'CreateRemoteThread']],
    ['SHELL32.dll', ['ShellExecuteA']],
  ]);
  expect(functionsOf(aFinding())).toEqual([]);
});

describe('how the score adds up', () => {
  const worst: ScorePart = { kind: 'worst', points: 55, severity: 'high', title: 'Packed code in section .text' };

  it('names every step with its points', () => {
    const score_parts: ScorePart[] = [
      worst, { kind: 'sure', points: 22, share: 0.9, measured: true }, { kind: 'more', points: 4, count: 2 }, { kind: 'limit', points: -2, limit: 79 },
    ];
    const { steps, note } = scoreSteps(aScan({ score: 79, score_parts, findings: [aFinding(), aFinding({ title: 'Text', severity: 'low' })] }));
    expect(steps.map(({ points }) => points)).toEqual([55, 22, 4, -2]);
    expect(steps.map(({ text }) => text)).toEqual([
      'The worst finding is "Packed code in section .text". It is rated High, and that starts at 55 points.',
      'The check is 90% sure of it, which decides the place in the range.',
      '2 more serious findings add 2 points each.',
      'Findings of this kind never give more than 79 points.',
    ]);
    expect(note).toMatch(/^Small signs add nothing/);
  });

  it('says when a check only knows yes or no, and when two checks agree', () => {
    expect(scoreSteps(aScan({ score_parts: [worst, { kind: 'sure', points: 12, share: 0.5, measured: false }] })).steps[1].text).toContain('half sure');
    expect(scoreSteps(aScan({ score_parts: [{ kind: 'two_checks', points: 80 }] })).steps[0].text).toContain('Two different checks');
  });

  it('does not make up steps for older scans', () => {
    const { steps, note } = scoreSteps(aScan());
    expect(steps).toEqual([]);
    expect(note).toContain('It is rated High, which gives 55 to 79 points. This scan is from before the steps were stored.');
  });

  it('is silent without a score', () => {
    expect(scoreSteps(aScan({ score: null, verdict: null }))).toEqual({ steps: [] });
    expect(scoreSteps(aScan({ score: 0, verdict: 'incomplete', findings: [] }))).toEqual({ steps: [] });
    expect(scoreSteps(aScan({ score: 0, verdict: 'clean', findings: [] })).note).toBe('No finding means 0 points.');
  });
});

describe('who signed a program', () => {
  const signed = { state: 'genuine', signer: 'Example Ltd', country: 'IN', authority: 'Good Authority', signed_at: '2026-09-15T08:00:00Z', withdrawn_checked: true };
  const facts = (changes: object = {}) => Object.fromEntries(signatureFacts({ ...signed, ...changes }));

  it('names the maker, the country and the authority', () => {
    expect(facts()).toMatchObject({ 'Signed by': 'Example Ltd, India', 'Certificate from': 'Good Authority', Withdrawn: 'No' });
    expect(facts({ country: 'somewhere' })['Signed by']).toBe('Example Ltd');
    expect(signatureFacts({ state: 'none' })).toEqual([]);
  });

  it('says what is not known', () => {
    expect(facts({ withdrawn_checked: false }).Withdrawn).toBe('The authority did not answer');
    expect(facts({ withdrawn_checked: undefined }).Withdrawn).toBeNull();
    expect(facts({ withdrawn_at: '2026-10-01T00:00:00Z' }).Withdrawn).toMatch(/^On /);
    expect(facts({ signed_at: null })['Signed on']).toBe('No confirmed time');
    expect(facts({ not_covered: 1200 })['Added after signing']).toBe('1,200 bytes');
  });
});

it('says what public lists know', () => {
  const asked = ['One', 'Two'];
  expect(knownFileFacts({ asked, malware: { list: 'Two', published: true } })[2][1]).toBe('Yes, listed by Two. Also listed as published software');
  expect(Object.fromEntries(knownFileFacts({ asked }))).toMatchObject({ 'Lists asked': 'One, Two', 'Known software': 'Not listed', 'Known malware': 'Not listed' });
  expect(Object.fromEntries(knownFileFacts({
    asked, software: { name: '7-Zip', version: '26.06', list: 'One' }, malware: { list: 'Two', reported_by: 'somebody' }, about: { ProductName: '7-Zip', CompanyName: 'Igor Pavlov' },
  }))).toMatchObject({
    'Known software': '7-Zip 26.06, listed by One', 'Known malware': 'Yes, listed by Two, reported by somebody', 'Calls itself': '7-Zip', 'Names as its maker': 'Igor Pavlov',
  });
});

it('lists every value to search for once', () => {
  const scan = aScan({
    checks: [
      aCheck('strings', 'found', '', { urls: ['https://example.test', 'https://example.test'], ips: ['203.0.113.24'] }),
      aCheck('network', 'found', '', { patterns: [{ from: ['203.0.113.66'] }], suspicious_dns: ['xkqz.example'] }),
    ],
  });
  expect(indicatorsOf(scan).map(({ kind, value }) => `${kind}: ${value}`)).toEqual([
    `SHA-256: ${'ab'.repeat(32)}`, 'File name: setup.exe', 'Web address: https://example.test', 'IP address: 203.0.113.24',
    'Attacking address: 203.0.113.66', 'Website name: xkqz.example',
  ]);
});

it('says when the contents are unusually random', () => {
  expect(randomnessOf(aScan())).toBe('7.90 of 8');
  expect(randomnessOf(aScan({ checks: [aCheck('entropy', 'found')] }))).toBe('7.90 of 8, unusually high');
});
