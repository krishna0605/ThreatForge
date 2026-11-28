import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ForgotForm, NewPasswordForm } from '@/components/site/account/ResetForms';

const fetchMock = jest.fn();
beforeEach(() => {
  fetchMock.mockReset().mockResolvedValue({ ok: true, status: 200, json: async () => ({ status: 'success' }) });
  global.fetch = fetchMock as unknown as typeof fetch;
  window.location.hash = '';
});

it('confirms the request without saying whether the account exists', async () => {
  render(<ForgotForm />);
  await userEvent.type(screen.getByLabelText('Email'), 'a@example.com');
  await userEvent.click(screen.getByRole('button', { name: 'Send reset link' }));
  expect(await screen.findByText(/has an account, a reset link is on its way/)).toBeInTheDocument();
});

it('saves a new password with the token from the email link', async () => {
  window.location.hash = '#access_token=abc&type=recovery';
  const replaceState = jest.spyOn(window.history, 'replaceState').mockImplementation(() => {});
  render(<NewPasswordForm />);
  await userEvent.type(await screen.findByLabelText('New password'), 'four quiet words');
  expect(replaceState).toHaveBeenCalledWith(null, '', '/');
  await userEvent.click(screen.getByRole('button', { name: 'Save password' }));
  expect(await screen.findByText('Your new password is saved.')).toBeInTheDocument();
  const [address, options] = fetchMock.mock.calls[0];
  expect(address).toContain('/auth/reset-password');
  expect(JSON.parse(options.body)).toEqual({ access_token: 'abc', password: 'four quiet words' });
});

it('offers a new link when the old one is incomplete', async () => {
  render(<NewPasswordForm />);
  expect(await screen.findByRole('link', { name: 'Send a new link' })).toHaveAttribute('href', '/forgot-password');
});
