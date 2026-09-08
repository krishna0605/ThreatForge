/**
 * @jest-environment node
 */
import { NextRequest } from 'next/server';
import { DELETE, GET, PATCH, POST } from '@/app/api/proxy/[...path]/route';

const ctx = (...path: string[]) => ({ params: Promise.resolve({ path }) });
const fetchMock = jest.fn();

beforeEach(() => {
  fetchMock.mockReset();
  global.fetch = fetchMock as unknown as typeof fetch;
});

function upstream(body: BodyInit | null, init: ResponseInit & { contentType?: string } = {}) {
  const headers = init.contentType ? { 'Content-Type': init.contentType } : undefined;
  return new Response(body, { status: init.status ?? 200, headers });
}

describe('API proxy route', () => {
  it('forwards GET with the auth header and query string', async () => {
    fetchMock.mockResolvedValue(upstream('{"ok":true}', { contentType: 'application/json' }));
    const req = new NextRequest('http://app.test/api/proxy/scans?page=2', {
      headers: { Authorization: 'Bearer abc' },
    });

    const res = await GET(req, ctx('scans'));

    expect(res.status).toBe(200);
    expect(await res.json()).toEqual({ ok: true });
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe('http://localhost:5000/api/scans?page=2');
    expect(init.method).toBe('GET');
    expect(init.headers.Authorization).toBe('Bearer abc');
    expect(init.body).toBeUndefined();
    expect(init.signal).toBeDefined();
  });

  it('supports PATCH and forwards its body', async () => {
    fetchMock.mockResolvedValue(upstream('{"updated":true}', { contentType: 'application/json' }));
    const req = new NextRequest('http://app.test/api/proxy/rules/1', {
      method: 'PATCH',
      body: JSON.stringify({ is_enabled: false }),
      headers: { 'Content-Type': 'application/json' },
    });

    const res = await PATCH(req, ctx('rules', '1'));

    expect(res.status).toBe(200);
    const [, init] = fetchMock.mock.calls[0];
    expect(init.method).toBe('PATCH');
    expect(new TextDecoder().decode(init.body)).toBe('{"is_enabled":false}');
  });

  it('forwards a DELETE body', async () => {
    fetchMock.mockResolvedValue(upstream(null, { status: 204 }));
    const req = new NextRequest('http://app.test/api/proxy/reports', {
      method: 'DELETE',
      body: JSON.stringify({ ids: ['a'] }),
      headers: { 'Content-Type': 'application/json' },
    });

    const res = await DELETE(req, ctx('reports'));

    expect(res.status).toBe(204);
    expect(new TextDecoder().decode(fetchMock.mock.calls[0][1].body)).toBe('{"ids":["a"]}');
  });

  it('passes non-JSON upstream errors through instead of a 503', async () => {
    fetchMock.mockResolvedValue(upstream('<html>Bad gateway</html>', { status: 502, contentType: 'text/html' }));
    const req = new NextRequest('http://app.test/api/proxy/health');

    const res = await GET(req, ctx('health'));

    expect(res.status).toBe(502);
    expect(res.headers.get('Content-Type')).toContain('text/html');
    expect(await res.text()).toContain('Bad gateway');
  });

  it('keeps multipart content types for uploads', async () => {
    fetchMock.mockResolvedValue(upstream('{"scan_id":"s1"}', { status: 202, contentType: 'application/json' }));
    const form = new FormData();
    form.append('file', new Blob(['MZ']), 'a.exe');
    const req = new NextRequest('http://app.test/api/proxy/scans', { method: 'POST', body: form });

    const res = await POST(req, ctx('scans'));

    expect(res.status).toBe(202);
    expect(fetchMock.mock.calls[0][1].headers['Content-Type']).toMatch(/^multipart\/form-data; boundary=/);
  });

  it('returns 504 when the backend times out', async () => {
    const timeout = new Error('The operation timed out');
    timeout.name = 'TimeoutError';
    fetchMock.mockRejectedValue(timeout);

    const res = await GET(new NextRequest('http://app.test/api/proxy/health'), ctx('health'));

    expect(res.status).toBe(504);
    expect(await res.json()).toEqual({ error: 'Backend timed out' });
  });

  it('returns 503 when the backend is unreachable', async () => {
    fetchMock.mockRejectedValue(new TypeError('fetch failed'));

    const res = await GET(new NextRequest('http://app.test/api/proxy/health'), ctx('health'));

    expect(res.status).toBe(503);
  });
});
