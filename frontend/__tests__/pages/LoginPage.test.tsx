import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import LoginForm from '@/components/site/account/LoginForm';

const push = jest.fn();
jest.mock('next/navigation', () => ({ useRouter: () => ({ push }) }));

const user = { id: 'u1', email: 'a@example.com', display_name: 'A', role: 'analyst' };
const tokens = { user, access_token: 'access', refresh_token: 'refresh' };
const reply = (status: number, body: unknown) => ({ ok: status < 400, status, json: async () => body });
const fetchMock = jest.fn();

/** The first calls wake the server and fetch the next page; replies here are for the ones after them. */
const AT_START = 2;
const answer = (...replies: ReturnType<typeof reply>[]) => {
  for (let call = 0; call < AT_START; call++) fetchMock.mockResolvedValueOnce(reply(200, {}));
  replies.forEach((value) => fetchMock.mockResolvedValueOnce(value));
};
const bodyOf = (call: number) => JSON.parse(fetchMock.mock.calls[AT_START + call][1].body);

const fillPassword = async (password = 'secret123') => {
  await userEvent.type(screen.getByLabelText('Email'), 'a@example.com');
  await userEvent.type(screen.getByLabelText('Password'), password);
  await userEvent.click(screen.getByRole('button', { name: 'Log in' }));
};

beforeEach(() => {
  jest.clearAllMocks();
  fetchMock.mockReset();
  global.fetch = fetchMock as unknown as typeof fetch;
  localStorage.clear();
  sessionStorage.clear();
  window.location.search = '';
});

describe('LoginForm', () => {
  it('wakes the server and fetches the next page as soon as it opens', async () => {
    answer();
    render(<LoginForm />);
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(AT_START));
    const asked = fetchMock.mock.calls.map(([url]) => url);
    expect(asked).toEqual(expect.arrayContaining(['/dashboard', expect.stringContaining('/health/live')]));
  });

  it('opens the dashboard without waiting for its data', async () => {
    answer(reply(200, { status: 'success', data: tokens }));
    render(<LoginForm />);
    await fillPassword();
    await waitFor(() => expect(push).toHaveBeenCalledWith('/dashboard'));
    expect(localStorage.getItem('access_token')).toBe('access');
    expect(JSON.parse(localStorage.getItem('user')!)).toEqual(user);
    expect(fetchMock).toHaveBeenCalledTimes(AT_START + 1);
  });

  it('stays on the page and explains a wrong password', async () => {
    answer(reply(401, { status: 'error', message: 'Invalid email or password' }));
    render(<LoginForm />);
    await fillPassword('wrong-one');
    expect(await screen.findByText(/do not match/)).toBeInTheDocument();
    expect(screen.getByLabelText('Email')).toHaveValue('a@example.com');
    expect(push).not.toHaveBeenCalled();
  });

  it('explains when the server cannot be reached', async () => {
    answer();
    fetchMock.mockRejectedValueOnce(new TypeError('Failed to fetch'));
    render(<LoginForm />);
    await fillPassword();
    expect(await screen.findByText(/server did not answer/)).toBeInTheDocument();
  });

  it('asks for a second factor and accepts a recovery code', async () => {
    answer(
      reply(200, { status: 'success', data: { mfa_required: true, temp_token: 'temp' } }),
      reply(200, { status: 'success', data: tokens }),
    );
    render(<LoginForm />);
    await fillPassword();
    await userEvent.type(await screen.findByLabelText('Two-factor code'), 'a1b2c3d4e5f6');
    await userEvent.click(screen.getByRole('button', { name: 'Confirm code' }));
    await waitFor(() => expect(push).toHaveBeenCalledWith('/dashboard'));
    expect(bodyOf(1)).toEqual({ totp_code: 'a1b2c3d4e5f6' });
    expect(fetchMock.mock.calls[AT_START + 1][1].headers.Authorization).toBe('Bearer temp');
    expect(sessionStorage.getItem('mfa_temp_token')).toBeNull();
  });

  it('continues a Google sign-in that needs a second factor', async () => {
    answer();
    sessionStorage.setItem('mfa_temp_token', 'temp');
    window.location.search = '?mfa=google';
    render(<LoginForm />);
    expect(await screen.findByLabelText('Two-factor code')).toBeInTheDocument();
  });
});
