import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import ScanPage from '@/components/work/ScanPage';
import * as api from '@/lib/api';
import { aCheck, aFinding, aScan } from '../samples';
import { show } from '../show';

jest.mock('next/navigation', () => ({ useRouter: () => ({ push: jest.fn() }), usePathname: () => '/scans/scan-1' }));
jest.mock('@/lib/api', () => ({ ...jest.requireActual('@/lib/api'), apiGet: jest.fn() }));
const apiGet = api.apiGet as jest.Mock;

beforeAll(() => {
  Element.prototype.scrollIntoView = jest.fn();
});

const checks = [
  aCheck('file'), aCheck('program', 'found'), aCheck('strings', 'found'), aCheck('entropy'), aCheck('network', 'not_needed'), aCheck('malware', 'failed'),
];
const findings = [aFinding(), aFinding({ title: 'Addresses', finding_type: 'strings', severity: 'info' })];
const fact = (name: string) => screen.getByText(name).nextElementSibling;

it('counts only checks that ran and found something serious', async () => {
  apiGet.mockResolvedValue(aScan({ checks, findings, duration_seconds: 0.16 }));
  show(<ScanPage id="scan-1" />);
  expect(await screen.findByText('Flagged checks')).toBeInTheDocument();
  expect(fact('Flagged checks')).toHaveTextContent('1 of 3');
  expect(fact('Worst finding')).toHaveTextContent('High');
  expect(fact('Duration')).toHaveTextContent('0.16 s');
  expect(fact('Status')).toHaveTextContent('Needs review');
});

it('never shows a score for an incomplete scan', async () => {
  apiGet.mockResolvedValue(aScan({ checks, findings: [], verdict: 'incomplete', score: 0 }));
  show(<ScanPage id="scan-1" />);
  const result = await screen.findByRole('region', { name: 'Result' });
  expect(result).toHaveTextContent('no score');
  expect(within(result).queryByText('0')).not.toBeInTheDocument();
});

it('leads from the summary to the details of a check', async () => {
  apiGet.mockResolvedValue(aScan({ checks, findings }));
  show(<ScanPage id="scan-1" />);
  await userEvent.click(await screen.findByRole('button', { name: /^entropy/ }));
  expect(screen.getByRole('tab', { selected: true })).toHaveTextContent('Randomness, Nothing found');
});

it('saves the result for other programs', async () => {
  apiGet.mockResolvedValue(aScan({ checks, findings }));
  show(<ScanPage id="scan-1" />);
  await userEvent.click(await screen.findByRole('button', { name: 'More actions' }));
  const saved = jest.fn();
  URL.createObjectURL = (blob) => (saved(blob), 'blob:data');
  URL.revokeObjectURL = jest.fn();
  apiGet.mockResolvedValue({ report: { scan_id: 'scan-1' } });
  await userEvent.click(screen.getByRole('button', { name: /JSON/ }));
  expect(apiGet).toHaveBeenLastCalledWith('/scans/scan-1/report');
  expect(saved).toHaveBeenCalledWith(expect.objectContaining({ type: 'application/json' }));
});

it('offers another try when a scan has failed', async () => {
  apiGet.mockResolvedValue(aScan({ status: 'failed', verdict: null, score: null, checks: [], findings: [], can_retry: true }));
  show(<ScanPage id="scan-1" />);
  expect(await screen.findByRole('button', { name: 'Run again' })).toBeInTheDocument();
  expect(fact('Status')).toHaveTextContent('Failed');
  expect(screen.queryByText('Flagged checks')).not.toBeInTheDocument();
  expect(screen.queryByRole('tablist')).not.toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Save as PDF' })).not.toBeInTheDocument();
});
