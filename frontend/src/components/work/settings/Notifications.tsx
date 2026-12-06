'use client';

import { useSyncExternalStore } from 'react';
import { Bell } from 'lucide-react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { saveMessageChoices, sendTestMessage, useMessageSettings, type MessageChoices, type MessageSettings } from '@/lib/account';
import { canPush, turnOffPush, turnOnPush } from '@/lib/push';
import { reasonOf, say } from '../Notice';
import { LoadFailed } from '../States';
import { Part, Row, SwitchRow, Waiting } from './Pieces';

const NEVER = () => () => {};

export default function Notifications() {
  const client = useQueryClient();
  const { data: settings, isError, refetch } = useMessageSettings();
  const supported = useSyncExternalStore(NEVER, canPush, () => true);
  const show = (changed: MessageSettings) => client.setQueryData(['message-settings'], changed);

  const choose = useMutation({
    mutationFn: saveMessageChoices,
    onSuccess: show,
    onError: (error) => say(reasonOf(error, 'The setting was not saved. Try again in a moment.'), true),
  });
  const browser = useMutation({
    mutationFn: (on: boolean) => (on ? turnOnPush(settings!.push_key!) : turnOffPush()),
    onSuccess: (changed) => (changed ? show(changed) : say('Your browser does not allow messages from this site. You can change that in the browser settings.', true)),
    onError: (error) => say(reasonOf(error, 'The browser could not be connected. Try again in a moment.'), true),
  });
  const test = useMutation({
    mutationFn: sendTestMessage,
    onSuccess: ({ sent }) => {
      const places = ['the bell menu', sent.email && 'your inbox', sent.push && 'your browser'].filter(Boolean);
      say(`Test sent. Look in ${new Intl.ListFormat('en').format(places as string[])}.`);
      client.invalidateQueries({ queryKey: ['notifications'] });
    },
    onError: (error) => say(reasonOf(error, 'The test message was not sent. Try again in a moment.'), true),
  });

  if (isError && !settings) return <LoadFailed what="Your notifications" retry={refetch} />;
  if (!settings) {
    return (
      <Part title="Notifications">
        <Waiting what="your notifications" />
      </Part>
    );
  }

  // While a change is on its way, its switch already shows it.
  const shown = { ...settings, ...(choose.isPending ? choose.variables : {}) };
  const row = (name: keyof MessageChoices, label: string, note: string, usable: boolean) => (
    <SwitchRow label={label} note={note} on={shown[name]} disabled={!usable} onChange={(on) => choose.mutate({ [name]: on })} />
  );

  return (
    <>
      <Part title="Email" note={settings.email_ready ? 'Sent to the address of your account.' : 'Emails are not set up on this server yet, so none are sent.'}>
        {row('email_threat_alerts', 'Dangerous files', 'When a scan finds a high or critical risk', settings.email_ready)}
        {row('email_scan_completions', 'Every finished scan', 'With the result and a link to it', settings.email_ready)}
      </Part>
      <Part
        title="Browser messages"
        note={
          !settings.push_key
            ? 'Browser messages are not set up on this server yet.'
            : supported
              ? 'Shown by your browser, even when ThreatForge is closed. One browser at a time.'
              : 'This browser cannot show messages from websites. On an iPhone, add ThreatForge to the home screen first.'
        }
        action={
          settings.push_key &&
          supported && (
            <button type="button" onClick={() => !browser.isPending && browser.mutate(!settings.push_on)} aria-disabled={browser.isPending} className={`btn btn-small ${settings.push_on ? 'btn-quiet' : 'btn-main'}`}>
              {settings.push_on ? 'Turn off browser messages' : 'Turn on in this browser'}
            </button>
          )
        }
      >
        {row('push_critical_alerts', 'Dangerous files', 'When a scan finds a high or critical risk', settings.push_on)}
        {row('push_scan_updates', 'Every finished scan', 'With the result', settings.push_on)}
      </Part>
      <Part title="Try it">
        <Row title="Test message" note="Goes to the bell at the top, and to every place that is turned on">
          <button type="button" onClick={() => !test.isPending && test.mutate()} aria-disabled={test.isPending} className="btn btn-quiet btn-small">
            <Bell size={18} strokeWidth={1.75} />
            Send a test
          </button>
        </Row>
      </Part>
    </>
  );
}
