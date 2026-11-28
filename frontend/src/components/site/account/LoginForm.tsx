'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';
import { ArrowLeft } from 'lucide-react';
import { confirmCode, hasPendingCode, logIn, pageAfterLogin, prepare, takeLoginNote, wakeServer, type Outcome } from '@/lib/session';
import Field from './Field';
import { ErrorNote, GoogleButton, SubmitButton } from './FormParts';

export default function LoginForm() {
  const router = useRouter();
  const [step, setStep] = useState<'password' | 'code'>('password');
  const [error, setError] = useState('');
  const [idle, setIdle] = useState(false);
  const [busy, setBusy] = useState(false);

  // Google sign-in returns here, either with a message or for a second factor.
  useEffect(() => {
    wakeServer();
    const query = new URLSearchParams(window.location.search);
    const timer = setTimeout(() => {
      if (query.get('error')) setError('Google sign-in did not finish. Try again, or use your email.');
      if (query.get('idle')) setIdle(true);
      if (query.get('mfa') && hasPendingCode()) setStep('code');
    });
    return () => clearTimeout(timer);
  }, []);

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) return;
    // Read the form itself: autofill can skip React's change events.
    const values = new FormData(event.currentTarget);
    setError('');
    setBusy(true);
    const result: Outcome =
      step === 'code'
        ? await confirmCode(String(values.get('code')).replace(/\s/g, ''))
        : await logIn(String(values.get('email')).trim(), String(values.get('password')));

    if (result.status === 'signed-in') {
      router.push(pageAfterLogin(window.location.search));
      return;
    }
    setBusy(false);
    if (result.status === 'code-needed') setStep('code');
    if (result.status === 'error') setError(result.message);
  };

  if (step === 'code') {
    return (
      <form key="code" onSubmit={submit} className="appear space-y-5">
        <Field
          label="Two-factor code"
          name="code"
          autoComplete="one-time-code"
          autoFocus
          autoCapitalize="none"
          spellCheck={false}
          required
          minLength={6}
          maxLength={14}
          invalid={!!error}
          hint="Use the 6 digits from your authenticator app, or one of your recovery codes."
        />
        <ErrorNote message={error} />
        <SubmitButton busy={busy}>Confirm code</SubmitButton>
        <button
          type="button"
          onClick={() => {
            setStep('password');
            setError('');
          }}
          className="link mx-auto flex"
        >
          <ArrowLeft size={16} strokeWidth={1.75} />
          Use another account
        </button>
      </form>
    );
  }

  return (
    <form key="password" onSubmit={submit} className="space-y-5">
      {idle && (
        <p role="status" className="rounded-[10px] bg-tint px-4 py-3 text-[0.9375rem] text-ink">
          You were signed out because nobody used the app for a while.
        </p>
      )}
      <Field label="Email" name="email" type="email" autoComplete="email" required invalid={!!error} />
      <Field
        label="Password"
        name="password"
        type="password"
        autoComplete="current-password"
        required
        invalid={!!error}
        aside={
          <Link href="/forgot-password" className="link text-[0.9375rem]">
            Forgot password?
          </Link>
        }
      />
      <ErrorNote message={error} />
      <SubmitButton busy={busy}>Log in</SubmitButton>
      <GoogleButton onError={setError} />
    </form>
  );
}
