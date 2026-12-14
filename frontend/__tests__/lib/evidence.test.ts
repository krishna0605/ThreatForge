import { functionsOf, indicatorsOf, matchedText, matchesOf, randomnessOf, scoreReasons } from '@/lib/evidence';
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

describe('why the score is what it is', () => {
  it('names the worst finding and its range', () => {
    expect(scoreReasons(aScan()).join(' ')).toContain('It is rated High, which gives 55 to 79 points.');
  });

  it('explains the step up when two checks agree', () => {
    const findings = [aFinding(), aFinding({ title: 'Looks like malware', finding_type: 'malware' }), aFinding({ title: 'Text', severity: 'low' })];
    const reasons = scoreReasons(aScan({ score: 80, verdict: 'malicious', findings }));
    expect(reasons[1]).toContain('lift the score to 80');
    expect(reasons[2]).toContain('Small signs do not change the score');
  });

  it('counts further serious findings', () => {
    const findings = [aFinding(), aFinding({ title: 'Rule matched', severity: 'medium' })];
    expect(scoreReasons(aScan({ findings }))[1]).toContain('One more serious finding adds 2 points.');
  });

  it('is silent without a score', () => {
    expect(scoreReasons(aScan({ score: null, verdict: null }))).toEqual([]);
    expect(scoreReasons(aScan({ score: 0, verdict: 'incomplete', findings: [] }))).toEqual([]);
    expect(scoreReasons(aScan({ score: 0, verdict: 'clean', findings: [] }))).toEqual(['No finding means 0 points.']);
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
