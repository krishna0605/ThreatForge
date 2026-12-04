import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import Library from '@/components/work/Library';
import { toCsv } from '@/components/work/save';
import NewScan from '@/components/work/NewScan';
import ScanPage from '@/components/work/ScanPage';
import Session from '@/components/work/Session';
import * as api from '@/lib/api';
import { uploadScan } from '@/lib/scans';
import { aCheck, aRow, aScan } from '../samples';
import { show } from '../show';

const push = jest.fn();
const replace = jest.fn();
let address = '';
jest.mock('next/navigation', () => ({
  useRouter: () => ({ push, replace }),
  usePathname: () => '/scans',
  useSearchParams: () => new URLSearchParams(address),
}));
jest.mock('@/lib/api', () => ({
  ...jest.requireActual('@/lib/api'),
  apiGet: jest.fn(),
  apiPost: jest.fn(),
  apiPut: jest.fn(),
  apiDelete: jest.fn(),
}));
jest.mock('@/lib/scans', () => ({ ...jest.requireActual('@/lib/scans'), uploadScan: jest.fn() }));

const apiGet = api.apiGet as jest.Mock;
const apiPost = api.apiPost as jest.Mock;
const apiPut = api.apiPut as jest.Mock;
const upload = uploadScan as jest.Mock;

const pageOf = (scans: unknown[], total = scans.length) => ({
  scans,
  pagination: { page: 1, per_page: 15, total, pages: Math.ceil(total / 15), has_next: total > 15, has_prev: false },
});

beforeAll(() => {
  Element.prototype.scrollIntoView = jest.fn();
});
beforeEach(() => {
  jest.clearAllMocks();
  [apiGet, apiPost, apiPut, upload].forEach((mock) => mock.mockReset());
  localStorage.clear();
  address = '';
  window.location.hash = '';
});

describe('Session', () => {
  it('sends people without a login to the login page, and remembers the page', () => {
    window.location.pathname = '/scans';
    window.location.search = '?show=clean';
    show(<Session>secret</Session>);
    expect(screen.queryByText('secret')).not.toBeInTheDocument();
    expect(window.location.replace).toHaveBeenCalledWith('/login?next=%2Fscans%3Fshow%3Dclean');
    window.location.search = '';
  });

  const signIn = (choices: Record<string, unknown>, lastUse: number) => {
    localStorage.setItem('access_token', 'token');
    localStorage.setItem('user', JSON.stringify({ id: 'u1', email: 'a@example.com', display_name: 'A' }));
    localStorage.setItem('last_use', String(lastUse));
    apiGet.mockResolvedValue({ session_timeout_enabled: false, session_timeout_minutes: 30, ...choices });
    show(<Session>secret</Session>);
  };
  const HOUR = 60 * 60_000;

  it('shows the page to signed-in people', async () => {
    signIn({}, Date.now() - HOUR);
    expect(await screen.findByText('secret')).toBeInTheDocument();
    await waitFor(() => expect(apiGet).toHaveBeenCalledWith('/security/preferences'));
    expect(localStorage.getItem('access_token')).toBe('token');
  });

  it('signs out after the chosen time without use', async () => {
    (global.fetch as jest.Mock).mockResolvedValue({ ok: true, status: 200, json: async () => ({}) });
    signIn({ session_timeout_enabled: true }, Date.now() - HOUR);
    await waitFor(() => expect(window.location.replace).toHaveBeenCalledWith('/login?idle=1&next=%2Fscans'));
    expect(localStorage.getItem('access_token')).toBeNull();
  });

  it('stays signed in while the app is used', async () => {
    signIn({ session_timeout_enabled: true }, Date.now() - HOUR / 4);
    await waitFor(() => expect(apiGet).toHaveBeenCalled());
    await act(async () => {});
    expect(localStorage.getItem('access_token')).toBe('token');
  });
});

describe('Library', () => {
  it('asks for the filters in the address and lists what comes back', async () => {
    address = 'q=setup&show=to_review&days=7&page=2';
    apiGet.mockResolvedValue(pageOf([aRow(), aRow({ id: 'scan-2', filename: 'cut.pcapng', verdict: 'incomplete', score: 0 })]));
    show(<Library />);
    expect(await screen.findByText('setup.exe')).toBeInTheDocument();
    expect(apiGet).toHaveBeenCalledWith('/scans?q=setup&show=to_review&days=7&sort=newest&page=2&per_page=15');
    expect(screen.getByText('69')).toBeInTheDocument();
    // A zero next to an incomplete scan would read as clean.
    expect(screen.queryByText('0')).not.toBeInTheDocument();
  });

  it('keeps a changed filter in the address and starts at the first page', async () => {
    window.location.search = '?q=setup&page=3';
    apiGet.mockResolvedValue(pageOf([aRow()]));
    show(<Library />);
    await userEvent.selectOptions(screen.getByLabelText('Result'), 'clean');
    expect(replace).toHaveBeenCalledWith('/scans?q=setup&show=clean', { scroll: false });
    window.location.search = '';
  });

  it('deletes chosen scans only after asking', async () => {
    apiGet.mockResolvedValue(pageOf([aRow()]));
    apiPost.mockResolvedValue({ deleted: 1 });
    show(<Library />);
    await userEvent.click(await screen.findByRole('checkbox', { name: /setup\.exe/ }));
    await userEvent.click(screen.getByRole('button', { name: 'Delete' }));
    expect(apiPost).not.toHaveBeenCalled();
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: /delete/i }));
    expect(apiPost).toHaveBeenCalledWith('/reports/batch-delete', { ids: ['scan-1'] });
    expect(await screen.findByText('1 scan deleted')).toBeInTheDocument();
  });

  it('tells an empty account from a search without results', async () => {
    apiGet.mockResolvedValue(pageOf([]));
    const first = show(<Library />);
    expect(await screen.findByText('No scans yet')).toBeInTheDocument();
    first.unmount();
    address = 'q=nothing';
    show(<Library />);
    expect(await screen.findByText('Nothing matches')).toBeInTheDocument();
  });

  it('exports names that a spreadsheet will not run', () => {
    const csv = toCsv([aRow({ filename: '=cmd|"/c calc"!A1.xls', verdict: null, status: 'failed', score: null })]);
    expect(csv.split('\r\n')[1]).toMatch(/^"'=cmd\|""\/c calc""!A1\.xls","failed","",/);
  });
});

describe('rows of the library', () => {
  it('offers what can be done with a finished scan', async () => {
    apiGet.mockResolvedValue(pageOf([aRow(), aRow({ id: 'scan-2', filename: 'waiting.exe', status: 'running', verdict: null, score: null })]));
    apiPost.mockResolvedValue({ deleted: 1 });
    show(<Library />);
    expect(await screen.findByRole('button', { name: 'Save setup.exe as PDF' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /waiting\.exe/ })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Delete setup.exe' }));
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: /delete/i }));
    expect(apiPost).toHaveBeenCalledWith('/reports/batch-delete', { ids: ['scan-1'] });
  });

  it('adds up how all reports ended', async () => {
    const counts = { total: 12, running: 1, failed: 1, to_review: 3, clean: 7, suspicious: 2, malicious: 0, incomplete: 1 };
    apiGet.mockImplementation(async (path: string) =>
      path.startsWith('/dashboard') ? { counts, activity: [], found: {}, severity: {} } : { reports: [aRow()], pagination: pageOf([aRow()]).pagination });
    show(<Library reports />);
    const totals = await screen.findByRole('list', { name: 'All reports' });
    expect(within(totals).getAllByRole('listitem').map(({ textContent }) => textContent)).toEqual(['10 reports', '7 clean', '2 suspicious', '1 incomplete']);
  });
});

describe('NewScan', () => {
  const choose = async (...names: string[]) => {
    const files = names.map((name) => {
      const file = new File(['content'], name);
      Object.defineProperty(file, 'slice', { value: () => ({ arrayBuffer: async () => new ArrayBuffer(0) }) });
      return file;
    });
    await userEvent.upload(screen.getByLabelText('Files to scan'), files, { applyAccept: false });
  };

  it('sends the chosen checks and opens the result', async () => {
    upload.mockResolvedValue('scan-9');
    show(<NewScan />);
    await choose('notes.txt');
    await userEvent.click(screen.getByRole('checkbox', { name: /Randomness/ }));
    await userEvent.click(screen.getByRole('radio', { name: 'Built-in' }));
    expect(screen.getByRole('checkbox', { name: /Hidden data/ })).toBeDisabled();
    await userEvent.click(screen.getByRole('button', { name: 'Start scan' }));
    await waitFor(() => expect(push).toHaveBeenCalledWith('/scans/scan-9'));
    expect(upload.mock.calls[0][1]).toMatchObject({ enable_entropy: 'false', enable_yara: 'true', yara_ruleset: 'builtin' });
  });

  it('leaves out files that cannot be scanned', async () => {
    show(<NewScan />);
    await choose('photo.heic');
    expect(screen.getByText('This type of file cannot be scanned.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Start scan' })).toBeDisabled();
  });

  it('keeps going after a failed upload and offers it again', async () => {
    upload.mockRejectedValueOnce(new api.ApiError('Rate limit exceeded', 429)).mockResolvedValue('scan-2');
    show(<NewScan />);
    await choose('a.txt', 'b.txt');
    await userEvent.click(screen.getByRole('button', { name: 'Scan 2 files' }));
    expect(await screen.findByText('Rate limit exceeded')).toBeInTheDocument();
    expect(screen.getByText('Started')).toBeInTheDocument();
    expect(push).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole('button', { name: 'Start scan' }));
    await waitFor(() => expect(push).toHaveBeenCalledWith('/scans'));
    expect(upload).toHaveBeenCalledTimes(3);
  });
});

describe('ScanPage', () => {
  it('follows a running scan until the result is there', async () => {
    jest.useFakeTimers();
    const running = { status: 'running', verdict: null, score: null, checks: [], findings: [] };
    const progress = (...states: (string | null)[]) =>
      ['File details', 'Detection rules', 'Network traffic', 'Malware model'].map((name, at) => ({ id: name, name, state: states[at] ?? null }));
    apiGet.mockResolvedValueOnce(aScan({ ...running, progress: progress() }));
    apiGet.mockResolvedValueOnce(aScan({ ...running, progress: progress('clear', 'found', 'not_needed') }));
    apiGet.mockResolvedValue(aScan());
    show(<ScanPage id="scan-1" />);
    await act(() => jest.advanceTimersByTimeAsync(10));
    expect(screen.getByText('Checking the file')).toBeInTheDocument();
    expect(screen.getAllByText('Running')).toHaveLength(4);
    await act(() => jest.advanceTimersByTimeAsync(310));
    expect(screen.getAllByRole('listitem').map((item) => item.textContent)).toEqual([
      'File detailsDone', 'Detection rulesDone', 'Network trafficNot needed', 'Malware modelRunning',
    ]);
    await act(() => jest.advanceTimersByTimeAsync(310));
    expect(screen.getByText('Take a closer look before you use this file')).toBeInTheDocument();
    jest.useRealTimers();
  });

  it('opens the evidence of a check from the address and with the arrow keys', async () => {
    window.location.hash = '#network';
    apiGet.mockResolvedValue(aScan({ checks: [aCheck('rules'), aCheck('network', 'not_needed', 'Only for network captures.')] }));
    show(<ScanPage id="scan-1" />);
    const tab = await screen.findByRole('tab', { name: /Network/ });
    expect(tab).toHaveAttribute('aria-selected', 'true');
    tab.focus();
    await userEvent.keyboard('{ArrowRight}');
    expect(screen.getByRole('tab', { name: 'Overview' })).toHaveFocus();
  });

  it('saves a review with its note', async () => {
    apiGet.mockResolvedValue(aScan());
    apiPut.mockResolvedValue({});
    show(<ScanPage id="scan-1" />);
    await userEvent.click(await screen.findByRole('button', { name: 'Mark as reviewed' }));
    const dialog = within(screen.getByRole('dialog'));
    await userEvent.type(dialog.getByRole('textbox'), 'Known installer');
    await userEvent.click(dialog.getByRole('button', { name: 'Mark as reviewed' }));
    expect(apiPut).toHaveBeenCalledWith('/scans/scan-1/review', { reviewed: true, note: 'Known installer' });
  });

  it('runs the checks again when some could not run', async () => {
    apiGet.mockResolvedValue(aScan({ verdict: 'incomplete', can_retry: true, checks: [aCheck('malware', 'failed', 'Asleep.')], findings: [] }));
    apiPost.mockResolvedValue({});
    show(<ScanPage id="scan-1" />);
    await userEvent.click(await screen.findByRole('button', { name: 'Run again' }));
    expect(apiPost).toHaveBeenCalledWith('/scans/scan-1/retry');
  });

  it('says so when the scan is gone', async () => {
    apiGet.mockRejectedValue(new api.ApiError('Scan not found', 404));
    show(<ScanPage id="gone" />);
    expect(await screen.findByText('This scan does not exist')).toBeInTheDocument();
  });

  it('creates and shows a link for sharing', async () => {
    const link = { id: 'l1', share_url: 'http://localhost/report/abc', created_at: '2026-12-24T10:00:00Z', expires_at: '2026-12-31T10:00:00Z' };
    const links: unknown[] = [];
    apiGet.mockImplementation(async (path: string) => (path.endsWith('/share') ? { links: [...links] } : aScan()));
    apiPost.mockImplementation(async () => links.push(link));
    show(<ScanPage id="scan-1" />);
    await userEvent.click(await screen.findByRole('button', { name: 'Share' }));
    await userEvent.click(await screen.findByRole('button', { name: 'Create a link' }));
    expect(await screen.findByText(link.share_url)).toBeInTheDocument();
  });
});
