/** Requests to the backend, and what happens when a sign-in runs out. */
import { apiGet, apiPost, apiUpload } from '@/lib/api';

const mockFetch = global.fetch as jest.Mock;
const answer = (status: number, body: unknown = {}) => ({ ok: status < 400, status, json: async () => body });
const sentTokens = () => mockFetch.mock.calls.map(([url, { headers }]) => [url.split('/').pop(), headers.Authorization]);

beforeEach(() => {
  localStorage.clear();
  mockFetch.mockReset();
  (window.location.replace as jest.Mock).mockClear();
});

it('sends the token and the body', async () => {
  localStorage.setItem('access_token', 'one');
  mockFetch.mockResolvedValue(answer(200, { id: 1 }));
  await expect(apiPost('/things', { name: 'x' })).resolves.toEqual({ id: 1 });
  const [url, options] = mockFetch.mock.calls[0];
  expect(url).toContain('/things');
  expect(options.headers).toEqual({ 'Content-Type': 'application/json', Authorization: 'Bearer one' });
  expect(JSON.parse(options.body)).toEqual({ name: 'x' });
});

it('leaves the type of an upload to the browser', async () => {
  mockFetch.mockResolvedValue(answer(201));
  await apiUpload('/scans', new FormData());
  expect(mockFetch.mock.calls[0][1].headers).toEqual({});
});

it('says why a request was refused', async () => {
  mockFetch.mockResolvedValue(answer(400, { error: 'Validation error', details: ['name: too long'] }));
  await expect(apiGet('/things')).rejects.toMatchObject({ message: 'Validation error (name: too long)', status: 400 });
});

describe('when the token has run out', () => {
  beforeEach(() => {
    localStorage.setItem('access_token', 'old');
    localStorage.setItem('refresh_token', 'renewal');
  });

  it('renews it once for all requests and tries again', async () => {
    mockFetch.mockImplementation(async (url: string, { headers }) => {
      if (url.endsWith('/auth/refresh')) return answer(200, { data: { access_token: 'new' } });
      return headers.Authorization === 'Bearer new' ? answer(200, { url }) : answer(401);
    });
    await Promise.all([apiGet('/a'), apiGet('/b')]);
    expect(sentTokens().filter(([path]) => path === 'refresh')).toEqual([['refresh', 'Bearer renewal']]);
    expect(localStorage.getItem('access_token')).toBe('new');
    expect(window.location.replace).not.toHaveBeenCalled();
  });

  it('goes to the login page when the sign-in is over', async () => {
    mockFetch.mockResolvedValue(answer(401, { error: 'Expired' }));
    await expect(apiGet('/a')).rejects.toMatchObject({ status: 401 });
    expect(localStorage.getItem('refresh_token')).toBeNull();
    expect(window.location.replace).toHaveBeenCalledWith('/login?next=%2F');
  });

  it('keeps the person signed in while the server is away', async () => {
    mockFetch.mockImplementation(async (url: string) => answer(url.endsWith('/auth/refresh') ? 503 : 401));
    await expect(apiGet('/a')).rejects.toMatchObject({ status: 503 });
    expect(localStorage.getItem('refresh_token')).toBe('renewal');
    expect(window.location.replace).not.toHaveBeenCalled();
  });
});
