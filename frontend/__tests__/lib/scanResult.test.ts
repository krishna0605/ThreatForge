import { describeResult, describeState, explain, findingsOf, techniquesOf, type Verdict } from '@/lib/scanResult';
import { aCheck, aFinding, aScan } from '../samples';

describe('describeResult', () => {
  it.each<[Verdict, number, string, string]>([
    ['clean', 0, 'Clean', 'good'],
    ['suspicious', 46, 'Suspicious', 'warning'],
    ['malicious', 85, 'Malicious', 'bad'],
    ['incomplete', 0, 'Incomplete', 'warning'],
  ])('shows a %s scan', (verdict, score, label, tone) => {
    expect(describeResult({ status: 'completed', verdict, score })).toEqual({
      label, tone, score, scoreText: `${score}/100`,
    });
  });

  it.each([
    ['completed', 'Not rated'],
    ['running', 'Scanning'],
    ['queued', 'Scanning'],
    ['failed', 'Failed'],
  ])('never calls a %s scan without a verdict clean', (status, label) => {
    expect(describeResult({ status })).toEqual({ label, tone: 'neutral', score: null, scoreText: 'No score' });
  });
});

describe('describeState', () => {
  it('is only green when the check ran and found nothing', () => {
    const scan = aScan();
    expect(describeState(aCheck('rules', 'clear'), scan)).toEqual({ label: 'Nothing found', tone: 'good' });
    expect(describeState(aCheck('malware', 'failed'), scan).tone).toBe('warning');
    expect(describeState(aCheck('network', 'not_needed'), scan).tone).toBe('neutral');
    expect(describeState(aCheck('network', 'off'), scan).label).toBe('Switched off');
  });

  it('raises an alarm for serious findings only', () => {
    const check = aCheck('strings', 'found');
    const small = aScan({ findings: [aFinding({ finding_type: 'strings', severity: 'low' })] });
    const serious = aScan({ findings: [aFinding({ finding_type: 'strings', severity: 'high' })] });
    expect(describeState(check, small)).toEqual({ label: '1 small sign', tone: 'neutral' });
    expect(describeState(check, serious)).toEqual({ label: '1 finding', tone: 'bad' });
    expect(findingsOf(small, 'rules')).toEqual([]);
  });

  it('gives a finding to the check that made it', () => {
    const scan = aScan({ findings: [aFinding({ check: 'signature' })] });
    expect(findingsOf(scan, 'signature')).toHaveLength(1);
    expect(findingsOf(scan, 'program')).toEqual([]);
  });

  it.each([
    ['signature', { state: 'genuine' }, 'Genuine', 'good'], ['signature', { state: 'unknown' }, 'Not confirmed', 'neutral'],
    ['signature', { state: 'none' }, 'Not signed', 'neutral'], ['known_files', { software: { name: '7-Zip' } }, 'Known software', 'good'],
    ['known_files', { software: null }, 'Not listed', 'neutral'], ['signature', undefined, 'Nothing found', 'good'],
  ])('names the answer of %s %j', (id, result, label, tone) => {
    expect(describeState(aCheck(id, 'clear', '', result), aScan())).toEqual({ label, tone });
  });
});

describe('explain', () => {
  it('tells what to do about a suspicious file', () => {
    const { title, text, next } = explain(aScan({ findings: [aFinding({ remediation: 'Unpack it.' })] }));
    expect(title).toMatch(/closer look/);
    expect(text).toBe('One finding needs an explanation.');
    expect(next).toBe('Unpack it.');
  });

  it('never calls a file clean when a check could not run', () => {
    const answer = explain(aScan({ verdict: 'incomplete', findings: [], checks: [aCheck('malware', 'failed', 'The service was asleep.')] }));
    expect(answer.text).toMatch(/not enough to call the file clean/);
    expect(answer.next).toBe('The service was asleep.');
  });

  it('mentions missing checks next to a finding', () => {
    expect(explain(aScan({ checks: [aCheck('malware', 'failed')] })).text).toMatch(/One check could not run/);
  });

  it('explains scans without a result', () => {
    const none = { verdict: null, score: null, checks: [], findings: [] };
    expect(explain(aScan({ ...none, status: 'failed', can_retry: true })).next).toBe('Run it again.');
    expect(explain(aScan(none)).title).toBe('This scan has no rating');
  });
});

it('names attack techniques only when something serious was found', () => {
  const research_evidence = { mitre_attack: [{ technique_id: 'T1112', technique_name: 'Modify Registry' }] };
  expect(techniquesOf(aScan({ research_evidence }))).toHaveLength(1);
  expect(techniquesOf(aScan({ research_evidence, findings: [aFinding({ severity: 'info' })] }))).toEqual([]);
  expect(techniquesOf(aScan())).toEqual([]);
});
