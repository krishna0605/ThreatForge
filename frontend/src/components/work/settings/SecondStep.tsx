'use client';

import { useEffect, useState } from 'react';
import { QRCodeSVG } from 'qrcode.react';
import { useQueryClient } from '@tanstack/react-query';
import { CopyButton } from '@/components/result/FileFacts';
import { confirmSecondStep, startSecondStep, stopSecondStep, type SecondStep } from '@/lib/account';
import Dialog from '../Dialog';
import { reasonOf } from '../Notice';
import { Input } from './Pieces';

const refused = (error: unknown) => reasonOf(error, 'That did not work. Try again in a moment.');

function CodeForm({ label, hint, action, look, work }: {
  label: string;
  hint?: string;
  action: string;
  look: string;
  work: (code: string) => Promise<void>;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) return;
    const code = String(new FormData(event.currentTarget).get('code')).replace(/\s/g, '');
    setBusy(true);
    setError('');
    try {
      await work(code);
    } catch (reason) {
      setError(refused(reason));
      setBusy(false);
    }
  };
  return (
    <form onSubmit={submit} className="mt-5 space-y-4">
      <Input label={label} hint={hint} name="code" autoComplete="one-time-code" autoCapitalize="none" spellCheck={false} required minLength={6} maxLength={14} />
      {error && (
        <p role="alert" className="text-danger">
          {error}
        </p>
      )}
      <button type="submit" aria-disabled={busy} className={`btn btn-small w-full ${look}`}>
        {action}
      </button>
    </form>
  );
}

export function SecondStepOn({ onClose }: { onClose: () => void }) {
  const client = useQueryClient();
  const [step, setStep] = useState<SecondStep | null>(null);
  const [error, setError] = useState('');
  const [done, setDone] = useState(false);

  useEffect(() => {
    let open = true;
    startSecondStep().then(
      (started) => open && setStep(started),
      (reason) => open && setError(refused(reason)),
    );
    return () => {
      open = false;
    };
  }, []);

  const close = () => {
    client.invalidateQueries({ queryKey: ['me'] });
    onClose();
  };

  if (done && step) {
    return (
      <Dialog title="Save your recovery codes" onClose={close}>
        <p className="mt-2">
          The second step is on. If you lose your phone, each of these codes signs you in once. They are not shown again, so keep them somewhere safe.
        </p>
        <ul className="mt-5 grid grid-cols-2 gap-x-6 gap-y-1.5 rounded-xl border border-line p-4 font-mono text-sm text-ink">
          {step.recovery_codes.map((code) => (
            <li key={code}>{code}</li>
          ))}
        </ul>
        <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
          <CopyButton text={step.recovery_codes.join('\n')} label="Copy all codes" />
          <button type="button" onClick={close} className="btn btn-main btn-small">
            I saved them
          </button>
        </div>
      </Dialog>
    );
  }

  return (
    <Dialog title="Set up the second step" onClose={close}>
      {error ? (
        <p role="alert" className="mt-3 text-danger">
          {error}
        </p>
      ) : (
        <>
          <p className="mt-2">Scan this code with an authenticator app, such as Google Authenticator, 1Password or Aegis. Then enter the six digits it shows.</p>
          <div className="mt-5 flex flex-wrap items-center gap-5">
            <div className="size-44 shrink-0 rounded-xl border border-line bg-white p-3">
              {step ? <QRCodeSVG value={step.qr_uri} size={150} title="Code for your authenticator app" /> : <div role="status" aria-label="Loading the code" className="waiting size-full rounded-lg" />}
            </div>
            {step && (
              <div className="min-w-0 flex-1 basis-40">
                <p className="text-sm">No camera? Enter this key in the app:</p>
                <p className="mt-1 mb-2 font-mono text-sm text-ink [overflow-wrap:anywhere]">{step.secret}</p>
                <CopyButton text={step.secret} label="Copy key" />
              </div>
            )}
          </div>
          {step && (
            <CodeForm
              label="Code from the app"
              action="Turn on"
              look="btn-main"
              work={async (code) => {
                await confirmSecondStep(code);
                setDone(true);
              }}
            />
          )}
        </>
      )}
    </Dialog>
  );
}

export function SecondStepOff({ onClose }: { onClose: () => void }) {
  const client = useQueryClient();
  return (
    <Dialog title="Turn off the second step?" onClose={onClose}>
      <p className="mt-2">From then on, your password alone is enough to sign in.</p>
      <CodeForm
        label="Code from the app"
        hint="One of your recovery codes works too"
        action="Turn off"
        look="bg-danger text-canvas"
        work={async (code) => {
          await stopSecondStep(code);
          await client.invalidateQueries({ queryKey: ['me'] });
          onClose();
        }}
      />
    </Dialog>
  );
}
