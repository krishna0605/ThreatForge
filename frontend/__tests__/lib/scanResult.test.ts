import { describeResult, describeState, explain, findingsOf, type Verdict } from '@/lib/scanResult';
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

describe('describeCheck', () => {
  const scan: RatedScan = {
    checks: [
      { id: 'rules', name: 'Rules', state: 'clear', reason: '12 rules checked.' },
      { id: 'malware', name: 'Malware model', state: 'failed', reason: 'The service could not be reached.' },
      { id: 'network', name: 'Network traffic', state: 'not_needed', reason: 'Not a capture.' },
    ],
  };

  it('is only green when the check ran', () => {
    expect(describeCheck(scan, 'rules')).toEqual({ text: 'Nothing found. 12 rules checked.', tone: 'good' });
    expect(describeCheck(scan, 'malware').tone).toBe('warning');
    expect(describeCheck(scan, 'network').tone).toBe('neutral');
    expect(describeCheck({}, 'rules').tone).toBe('neutral');
    expect(describeState('off').label).toBe('Switched off');
  });
});
