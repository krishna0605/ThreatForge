import { ask } from '@/lib/ask';
import { EARLY_SCRIPT, takeEarly, takeEarlyData } from '@/lib/early';

const answer = (body: unknown, ok = true) => {
  const response = { ok, status: ok ? 200 : 500, json: async () => body, clone: () => response };
  return response;
};
const settle = () => new Promise((resolve) => setTimeout(resolve));

/** Runs the script the way the top of a page does. */
function open(address: string) {
  window.location.pathname = address;
  (0, eval)(EARLY_SCRIPT);
}

describe('early answers', () => {
  const fetched = jest.fn();
  beforeEach(() => {
    localStorage.setItem('access_token', 'token');
    window.early = undefined;
    fetched.mockReset().mockImplementation(async (url: string) => answer({ from: url }));
    global.fetch = fetched as unknown as typeof fetch;
  });

  const asked = () => fetched.mock.calls.map(([url]) => url as string);

  it('asks for what the page shows', () => {
    open('/scans');
    expect(asked()).toContain('/api/proxy/scans?sort=newest&page=1&per_page=15');
    expect(asked()).toHaveLength(3);
  });

  it('asks for one scan or one rule by its number', () => {
    const id = '0a1b2c3d-0000-4000-8000-0123456789ab';
    open(`/reports/${id}`);
    expect(asked()).toContain(`/api/proxy/scans/${id}`);
    open(`/rules/${id}`);
    expect(asked()).toContain(`/api/proxy/rules/${id}`);
  });

  it('asks for nothing when nobody is signed in', () => {
    localStorage.clear();
    open('/scans');
    expect(asked()).toHaveLength(0);
  });

  it('hands an answer out once', async () => {
    open('/rules');
    expect(takeEarlyData('/rules')).toBeUndefined();
    await settle();
    expect(takeEarlyData('/rules')).toEqual({ from: '/api/proxy/rules' });
    expect(takeEarlyData('/rules')).toBeUndefined();
    expect(takeEarly('/rules')).toBeUndefined();
  });

  it('shows an answer that is there without waiting', async () => {
    open('/rules');
    await settle();
    const request = ask('/rules', ({ from }: { from: string }) => from);
    expect(request.initialData()).toBe('/api/proxy/rules');
    expect(request.initialData()).toBeUndefined();
  });

  it('leaves a refusal to the normal request', async () => {
    fetched.mockImplementation(async () => answer({ error: 'No' }, false));
    open('/rules');
    await settle();
    expect(takeEarlyData('/rules')).toBeUndefined();
    expect((await takeEarly('/rules'))?.status).toBe(500);
  });
});
