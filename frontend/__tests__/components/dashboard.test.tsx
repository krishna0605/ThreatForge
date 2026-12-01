import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import Dashboard from '@/components/work/Dashboard';
import * as api from '@/lib/api';
import { aRow } from '../samples';
import { show } from '../show';

jest.mock('next/navigation', () => ({ useRouter: () => ({}), usePathname: () => '/dashboard' }));
jest.mock('@/lib/api', () => ({ ...jest.requireActual('@/lib/api'), apiGet: jest.fn() }));
jest.mock('@/components/site/artwork/useArtwork', () => ({ useArtwork: () => ({ canvasRef: { current: null }, ready: true }) }));
const apiGet = api.apiGet as jest.Mock;

const counts = { total: 3, running: 0, failed: 0, to_review: 0, clean: 3, suspicious: 0, malicious: 0, incomplete: 0 };
const open = (changes: Partial<typeof counts>, person = { display_name: 'Asha Rao', email: 'asha@example.com' }, scans = [aRow()]) => {
  localStorage.setItem('access_token', 'token');
  localStorage.setItem('user', JSON.stringify({ id: 'u1', ...person }));
  apiGet.mockImplementation(async (path: string) =>
    path.startsWith('/dashboard') ? { counts: { ...counts, ...changes }, activity: [], found: {}, severity: {} } : { scans, pagination: { total: scans.length } });
  return show(<Dashboard />);
};
beforeEach(() => {
  localStorage.clear();
  apiGet.mockReset();
});

it.each([
  [{ display_name: 'Asha Rao', email: 'asha@example.com' }, 'Welcome back, Asha'],
  [{ display_name: '', email: 'sam.lee@example.com' }, 'Welcome back, sam.lee'],
])('welcomes %j', (person, words) => {
  open({}, person);
  expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(words);
});

it.each([
  [{ to_review: 1 }, 'One scan is waiting for your review.', 'Review now'],
  [{ to_review: 4 }, '4 scans are waiting for your review.', 'Review now'],
  [{}, 'You have reviewed everything.', 'View reports'],
  [{ total: 0 }, 'Upload a file to get your first result.', 'View reports'],
])('says what comes next for %j', async (changes, words, button) => {
  open(changes);
  expect(await screen.findByText(words)).toBeInTheDocument();
  expect(screen.getByRole('link', { name: button })).toBeInTheDocument();
});

it('asks for other scans when a filter is chosen', async () => {
  open({});
  expect(await screen.findByRole('link', { name: 'setup.exe' })).toHaveAttribute('href', '/scans/scan-1');
  await userEvent.click(screen.getByRole('button', { name: 'Needs review' }));
  expect(apiGet).toHaveBeenLastCalledWith('/scans?show=to_review&per_page=5');
  expect(screen.getByRole('link', { name: /View all/ })).toHaveAttribute('href', '/scans?show=to_review');
});

it('helps with the first scan', async () => {
  open({ total: 0 }, undefined, []);
  expect(await screen.findByText('No scans yet')).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Scan a file' })).toHaveAttribute('href', '/scans/new');
});
