'use client';

import dynamic from 'next/dynamic';
import Link from 'next/link';
import { useState } from 'react';
import { Laptop, Smartphone, Trash2 } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import {
  allowNetwork,
  changePassword,
  endDevice,
  endOtherDevices,
  removeNetwork,
  saveSecurityChoices,
  useAllowlist,
  useDevices,
  useMe,
  useSecurityChoices,
  type Device,
} from '@/lib/account';
import { plural, shortDate } from '@/lib/format';
import { reasonOf, say } from '../Notice';
import { Input, Part, Row, SwitchRow, useSave, Waiting } from './Pieces';

const SecondStepOn = dynamic(() => import('./SecondStep').then((all) => all.SecondStepOn), { ssr: false });
const SecondStepOff = dynamic(() => import('./SecondStep').then((all) => all.SecondStepOff), { ssr: false });

export default function Security() {
  return (
    <>
      <Part title="Signing in">
        <Password />
        <SecondStep />
      </Part>
      <Part title="Protection">
        <IdleTime />
        <Networks />
        <Row title="Activity" note="Sign-ins, changed settings and scans, with the address they came from">
          <Link href="/settings/activity" className="btn btn-quiet btn-small">
            Show activity
          </Link>
        </Row>
      </Part>
      <Devices />
    </>
  );
}

function Password() {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const client = useQueryClient();
  const save = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) return;
    const values = new FormData(event.currentTarget);
    setBusy(true);
    try {
      const { signed_out } = await changePassword(String(values.get('current')), String(values.get('new')));
      setOpen(false);
      client.invalidateQueries({ queryKey: ['devices'] });
      say(signed_out ? `Password changed. ${plural(signed_out, 'other device')} signed out.` : 'Password changed');
    } catch (error) {
      say(reasonOf(error, 'The password was not changed. Try again in a moment.'), true);
    }
    setBusy(false);
  };
  return (
    <div>
      <Row
        title="Password"
        note={
          <>
            Joined with Google?{' '}
            <Link href="/forgot-password" className="text-accent underline underline-offset-4">
              Create a password by email
            </Link>
          </>
        }
      >
        <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} className="btn btn-quiet btn-small">
          {open ? 'Cancel' : 'Change password'}
        </button>
      </Row>
      {open && (
        <form onSubmit={save} className="max-w-md space-y-4 pb-6">
          <Input label="Current password" name="current" type="password" autoComplete="current-password" required autoFocus />
          <Input label="New password" name="new" type="password" autoComplete="new-password" required minLength={8} maxLength={72} hint="At least 8 characters. Your other devices are signed out." />
          <button type="submit" aria-disabled={busy} className="btn btn-main btn-small">
            Save password
          </button>
        </form>
      )}
    </div>
  );
}

function SecondStep() {
  const { data: me } = useMe();
  const [open, setOpen] = useState(false);
  const left = me?.recovery_codes_left ?? 0;
  if (!me) return <Waiting what="the second step" />;
  return (
    <>
      <Row
        title="Second step"
        note={
          <>
            After your password, a code from an app on your phone. Google checks its own sign-ins.
            {me.mfa_enabled && (
              <span className={`block ${left < 3 ? 'text-caution' : ''}`}>
                {left ? `${plural(left, 'recovery code')} left` : 'No recovery codes left'}
                {left < 3 && '. Turn the second step off and on again to get new ones.'}
              </span>
            )}
          </>
        }
      >
        <div className="flex items-center gap-4">
          <span className={me.mfa_enabled ? 'font-medium text-good' : 'text-mute'}>{me.mfa_enabled ? 'On' : 'Off'}</span>
          <button type="button" onClick={() => setOpen(true)} className={`btn btn-small ${me.mfa_enabled ? 'btn-quiet' : 'btn-main'}`}>
            {me.mfa_enabled ? 'Turn off' : 'Set up'}
          </button>
        </div>
      </Row>
      {me.mfa_enabled && <CodeAfterGoogle />}
      {open && (me.mfa_enabled ? <SecondStepOff onClose={() => setOpen(false)} /> : <SecondStepOn onClose={() => setOpen(false)} />)}
    </>
  );
}

function CodeAfterGoogle() {
  const { data: choices } = useSecurityChoices();
  const { mutate } = useSave(saveSecurityChoices, { refresh: [['security-choices']], failure: 'The setting was not saved. Try again in a moment.', done: 'Setting saved' });
  if (!choices) return null;
  return (
    <SwitchRow
      label="Also ask after signing in with Google"
      note="For accounts where Google alone is not enough"
      on={choices.google_second_step}
      onChange={(google_second_step) => mutate({ google_second_step })}
    />
  );
}

const FIRST_DEVICES = 5;

function Devices() {
  const [all, setAll] = useState(false);
  const { data, isError } = useDevices();
  const devices = data?.toSorted((a, b) => Number(b.is_current) - Number(a.is_current));
  const one = useSave(endDevice, { refresh: [['devices']], failure: 'The device is still signed in. Try again in a moment.', done: 'Device signed out' });
  const others = useSave(endOtherDevices, {
    refresh: [['devices']],
    failure: 'The other devices are still signed in. Try again in a moment.',
    done: ({ signed_out }) => `${plural(signed_out, 'device')} signed out`,
  });
  return (
    <Part
      title="Your devices"
      note="Where your account is signed in right now"
      action={
        devices &&
        devices.length > 1 && (
          <button type="button" onClick={() => !others.isPending && others.mutate(undefined)} aria-disabled={others.isPending} className="btn btn-quiet btn-small">
            Sign out all other devices
          </button>
        )
      }
    >
      {isError && !devices ? (
        <p className="py-4">The devices did not load. Reload the page to try again.</p>
      ) : !devices ? (
        <Waiting what="your devices" />
      ) : (
        <>
          <ul className="divide-y divide-line">
            {(all ? devices : devices.slice(0, FIRST_DEVICES)).map((device) => (
              <DeviceRow key={device.id} device={device} onEnd={() => !one.isPending && one.mutate(device.id)} />
            ))}
          </ul>
          {!all && devices.length > FIRST_DEVICES && (
            <button type="button" onClick={() => setAll(true)} className="link my-3.5">
              Show all {devices.length} devices
            </button>
          )}
        </>
      )}
    </Part>
  );
}

const PHONES = ['iPhone', 'iPad', 'Android'];

function DeviceRow({ device, onEnd }: { device: Device; onEnd: () => void }) {
  const known = [device.browser, device.os].filter((part) => part && !/^unknown/i.test(part));
  const name = known.join(' on ') || 'Unknown device';
  const Icon = PHONES.includes(device.os ?? '') ? Smartphone : Laptop;
  return (
    <li className="flex items-center gap-3.5 py-3.5">
      <span className="stamp">
        <Icon size={20} strokeWidth={1.75} />
      </span>
      <div className="min-w-0 flex-1">
        <p className="font-medium text-ink">{name}</p>
        <p className="text-[0.8125rem] leading-5 text-mute [overflow-wrap:anywhere]">
          {device.is_current ? <span className="text-good">This device</span> : `Last used ${shortDate(device.last_active_at ?? device.created_at)}`}
          {device.ip_address && ` · ${device.ip_address}`}
        </p>
      </div>
      {!device.is_current && (
        <button type="button" onClick={onEnd} aria-label={`Sign out ${name}`} className="choice text-danger hover:text-danger">
          Sign out
        </button>
      )}
    </li>
  );
}

const TIMES = [
  [15, '15 minutes'],
  [30, '30 minutes'],
  [60, '1 hour'],
  [240, '4 hours'],
] as const;

function IdleTime() {
  const { data: choices } = useSecurityChoices();
  const { mutate } = useSave(saveSecurityChoices, { refresh: [['security-choices']], failure: 'The setting was not saved. Try again in a moment.', done: 'Setting saved' });
  return (
    <Part title="Sign out when idle" note="Protects your account on shared computers. It applies to every device you use.">
      {!choices ? (
        <Waiting what="the setting" />
      ) : (
        <>
          <SwitchRow
            label="Sign me out when I am away"
            on={choices.session_timeout_enabled}
            onChange={(session_timeout_enabled) => mutate({ session_timeout_enabled })}
          />
          {choices.session_timeout_enabled && (
            <label className="mt-3 flex flex-wrap items-center gap-3">
              After
              <select
                value={choices.session_timeout_minutes}
                onChange={(event) => mutate({ session_timeout_minutes: Number(event.target.value) })}
                className="control"
              >
                {TIMES.map(([minutes, name]) => (
                  <option key={minutes} value={minutes}>
                    {name}
                  </option>
                ))}
              </select>
              without a click or key press
            </label>
          )}
        </>
      )}
    </Part>
  );
}

function Networks() {
  const { data: list } = useAllowlist();
  const refresh = [['allowlist'], ['security-choices']];
  const failure = 'The list was not changed. Try again in a moment.';
  const turn = useSave((ip_whitelist_enabled: boolean) => saveSecurityChoices({ ip_whitelist_enabled }), { refresh, failure, done: 'Setting saved' });
  const add = useSave(({ network, label }: { network: string; label: string }) => allowNetwork(network, label), { refresh, failure, done: 'Address added' });
  const remove = useSave(removeNetwork, { refresh, failure, done: 'Address removed' });

  const submit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (add.isPending) return;
    const form = event.currentTarget;
    const values = new FormData(form);
    add.mutate({ network: String(values.get('network')).trim(), label: String(values.get('label')).trim() }, { onSuccess: () => form.reset() });
  };

  return (
    <Part title="Allowed addresses" note="Accepts new sign-ins and API keys from these internet addresses only. Devices that are already signed in stay signed in.">
      {!list ? (
        <Waiting what="the allowed addresses" />
      ) : (
        <>
          <SwitchRow label="Only allow the addresses below" on={list.enabled} onChange={(on) => turn.mutate(on)} />
          {list.entries.length > 0 && (
            <ul className="mt-3 divide-y divide-line border-y border-line">
              {list.entries.map(({ id, cidr_range, label }) => (
                <li key={id} className="flex items-center gap-4 py-2">
                  <span className="min-w-0 flex-1">
                    <span className="font-mono text-sm text-ink [overflow-wrap:anywhere]">{cidr_range.replace(/\/(32|128)$/, '')}</span>
                    {label && <span className="block truncate text-sm text-mute">{label}</span>}
                  </span>
                  <button type="button" onClick={() => !remove.isPending && remove.mutate(id)} aria-label={`Remove ${cidr_range}`} className="tool">
                    <Trash2 size={16} strokeWidth={1.75} />
                  </button>
                </li>
              ))}
            </ul>
          )}
          {list.your_address && (
            <p className="mt-4 flex flex-wrap items-center gap-x-3">
              <span>
                Your address now: <span className="font-mono text-sm text-ink">{list.your_address}</span>
              </span>
              {!list.covers_you && (
                <button
                  type="button"
                  onClick={() => !add.isPending && add.mutate({ network: list.your_address!, label: '' })}
                  className="font-medium text-accent underline underline-offset-4"
                >
                  Add it
                </button>
              )}
            </p>
          )}
          <form onSubmit={submit} className="mt-4 grid items-end gap-3 sm:grid-cols-[1fr_1fr_auto]">
            <Input label="Address or network" name="network" placeholder="203.0.113.0/24" required maxLength={50} spellCheck={false} />
            <Input label="Name" name="label" placeholder="Office" maxLength={60} />
            <button type="submit" aria-disabled={add.isPending} className="btn btn-quiet btn-small">
              Add
            </button>
          </form>
        </>
      )}
    </Part>
  );
}
