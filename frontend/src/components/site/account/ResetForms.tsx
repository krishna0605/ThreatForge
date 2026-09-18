'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';
import { CircleCheck, MailCheck } from 'lucide-react';
import { readResetToken, requestReset, saveNewPassword, wakeServer } from '@/lib/session';
import Field from './Field';
import { ErrorNote, SubmitButton } from './FormParts';

export function ForgotForm() {
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [sentTo, setSentTo] = useState('');
  useEffect(wakeServer, []);

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) return;
    const email = String(new FormData(event.currentTarget).get('email')).trim();
    setError('');
    setBusy(true);
    const result = await requestReset(email);
    setBusy(false);
    if (result.status === 'error') setError(result.message);
    else setSentTo(email);
  };

  if (sentTo) {
    return (
      <div role="status" className="appear flex items-start gap-3">
        <MailCheck size={20} strokeWidth={1.75} className="mt-1 shrink-0 text-accent" />
        <p>
          If <strong className="font-medium">{sentTo}</strong> has an account, a reset link is on its way. Check your spam
          folder too.
        </p>
      </div>
    );
  }

  return (
    <form onSubmit={submit} className="space-y-5">
      <Field label="Email" name="email" type="email" autoComplete="email" required invalid={!!error} />
      <ErrorNote message={error} />
      <SubmitButton busy={busy}>Send reset link</SubmitButton>
    </form>
  );
}

export function NewPasswordForm() {
  const [token, setToken] = useState<string | null>();
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => {
      setToken(readResetToken());
      // Keep the token out of the address bar and the browser history.
      window.history.replaceState(null, '', window.location.pathname);
    });
    return () => clearTimeout(timer);
  }, []);

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy || !token) return;
    setError('');
    setBusy(true);
    const result = await saveNewPassword(token, String(new FormData(event.currentTarget).get('password')));
    setBusy(false);
    if (result.status === 'error') setError(result.message);
    else setSaved(true);
  };

  if (saved) {
    return (
      <div role="status" className="appear">
        <p className="flex items-center gap-3">
          <CircleCheck size={20} strokeWidth={1.75} className="shrink-0 text-good" />
          Your new password is saved.
        </p>
        <Link href="/login" className="btn btn-main mt-6 w-full">
          Log in
        </Link>
      </div>
    );
  }

  if (token === null) {
    return (
      <>
        <p>This link is incomplete or has expired. Reset links work once and for a short time.</p>
        <Link href="/forgot-password" className="btn btn-main mt-6 w-full">
          Send a new link
        </Link>
      </>
    );
  }

  return (
    <form onSubmit={submit} className="space-y-5">
      <Field
        label="New password"
        name="password"
        type="password"
        autoComplete="new-password"
        required
        minLength={8}
        invalid={!!error}
        hint="At least 8 characters. A few unrelated words work well."
      />
      <ErrorNote message={error} />
      <SubmitButton busy={busy}>Save password</SubmitButton>
    </form>
  );
}
