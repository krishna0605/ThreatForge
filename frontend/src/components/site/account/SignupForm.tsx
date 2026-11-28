'use client';

import { useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';
import { MailCheck } from 'lucide-react';
import { prepare, signUp, wakeServer } from '@/lib/session';
import Field from './Field';
import { ErrorNote, GoogleButton, SubmitButton } from './FormParts';

export default function SignupForm() {
  const router = useRouter();
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [checkEmail, setCheckEmail] = useState(false);
  useEffect(() => {
    wakeServer();
    prepare('/dashboard');
  }, []);

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) return;
    const values = new FormData(event.currentTarget);
    setError('');
    setBusy(true);
    const result = await signUp(
      String(values.get('name')).trim(),
      String(values.get('email')).trim(),
      String(values.get('password')),
    );
    if (result.status === 'signed-in') {
      router.push('/dashboard');
      return;
    }
    setBusy(false);
    if (result.status === 'done') setCheckEmail(true);
    if (result.status === 'error') setError(result.message);
  };

  if (checkEmail) {
    return (
      <p role="status" className="appear flex items-start gap-3">
        <MailCheck size={20} strokeWidth={1.75} className="mt-1 shrink-0 text-accent" />
        Open the link we sent to your email to finish creating the account.
      </p>
    );
  }

  return (
    <form onSubmit={submit} className="space-y-5">
      <GoogleButton onError={setError} />
      <Field label="Name" name="name" autoComplete="name" required minLength={2} maxLength={50} />
      <Field label="Email" name="email" type="email" autoComplete="email" required />
      <Field
        label="Password"
        name="password"
        type="password"
        autoComplete="new-password"
        required
        minLength={8}
        hint="At least 8 characters. A few unrelated words work well."
      />
      <ErrorNote message={error} />
      <SubmitButton busy={busy}>Create account</SubmitButton>
      <p className="text-center text-sm text-mute">Only upload files you have permission to inspect.</p>
    </form>
  );
}
