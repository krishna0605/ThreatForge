import { screen } from '@testing-library/react';
import { CheckDetail } from '@/components/result/CheckDetail';
import type { Check } from '@/lib/scans';
import { show } from '../show';

const check = (id: string, result: object) => ({ id, name: id, state: 'done', result }) as unknown as Check;

describe('the program model on a result page', () => {
  it('says why a program was rated high', () => {
    show(<CheckDetail check={check('malware', {
      label: 'malicious',
      score: 93.4,
      model_version: '2.0.0',
      reasons: ['It has no digital signature'],
      features: { size: 61952, sections: 3, libraries: 1, functions: 1061, signed: false },
    })} />);
    expect(screen.getByRole('img', { name: '93 of 100, suspicious from 50 and malicious from 80' })).toBeInTheDocument();
    expect(screen.getByText('It has no digital signature')).toBeInTheDocument();
    expect(screen.getByText('1,061 from 1 library')).toBeInTheDocument();
    expect(screen.getByText(/half a million real programs/)).toBeInTheDocument();
  });

  it('asks for a new scan when an earlier model gave the answer', () => {
    show(<CheckDetail check={check('malware', { label: 'suspicious', score: 61, model_version: '1.0.0', features: { suspicious_imports: ['WinExec'] } })} />);
    expect(screen.getByText(/Scan the file again/)).toBeInTheDocument();
    expect(screen.queryByText(/half a million/)).not.toBeInTheDocument();
  });
});
