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

describe('hidden data on a result page', () => {
  const picture = { dimensions: { width: 1200, height: 800 }, format: 'PNG' };

  it('shows how much of the picture looks replaced', () => {
    show(<CheckDetail check={check('hidden_data', {
      has_hidden_data: true, attached: null, features: picture,
      bits: { checked: true, score: 91, share: 0.31, methods: { 'RS analysis': 0.31, 'sample pairs': 0.32, 'weighted stego': 0.29 } },
    })} />);
    expect(screen.getByRole('img', { name: '91 of 100, suspicious from 50' })).toBeInTheDocument();
    expect(screen.getByText('32%')).toBeInTheDocument();
    expect(screen.getByText('Nothing')).toBeInTheDocument();
  });

  it('says when the colors could not be checked, and what is attached', () => {
    show(<CheckDetail check={check('hidden_data', {
      has_hidden_data: true, features: { ...picture, format: 'JPEG' }, attached: { kind: 'zip archive', size: 2048 },
      bits: { checked: false, reason: 'JPEG compression changes the lowest bits.' },
    })} />);
    expect(screen.getByText(/could not be checked. JPEG compression/)).toBeInTheDocument();
    expect(screen.getByText(/zip archive/)).toBeInTheDocument();
  });

  it('asks for a new scan when an earlier model gave the answer', () => {
    show(<CheckDetail check={check('hidden_data', { has_hidden_data: false, confidence: 0.2, features: { dimensions: picture.dimensions, chi_square: 1.2 } })} />);
    expect(screen.getByText(/Scan the file again/)).toBeInTheDocument();
  });
});

describe('traffic on a result page', () => {
  it('names the attacks', () => {
    show(<CheckDetail check={check('network', {
      packet_count: 1405, unique_flows: 400, seconds: 4,
      patterns: [
        { kind: 'port_scan', title: '203.0.113.66 tried 400 ports of 192.168.1.5', from: ['203.0.113.66'], attack_like: null, connections: 400, seconds: 4 },
        { kind: 'password_guessing', title: '203.0.113.66 signed in to SSH on 192.168.1.5 60 times', from: ['203.0.113.66'], attack_like: 0.97, connections: 60, seconds: 30 },
      ],
    })} />);
    expect(screen.getByText('203.0.113.66 tried 400 ports of 192.168.1.5')).toBeInTheDocument();
    expect(screen.getByText('Nothing to compare')).toBeInTheDocument();
    expect(screen.getByText('97%')).toBeInTheDocument();
  });

  it('still shows older results', () => {
    show(<CheckDetail check={check('network', { packet_count: 12, unique_flows: 2, is_anomalous: false })} />);
    expect(screen.getByText('Unusual pattern')).toBeInTheDocument();
    expect(screen.queryByText('Attacks')).not.toBeInTheDocument();
  });
});
