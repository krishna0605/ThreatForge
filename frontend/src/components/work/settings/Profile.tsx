'use client';

import { useTheme } from 'next-themes';
import { saveName, useMe } from '@/lib/account';
import { dayDate } from '@/lib/format';
import { savePerson } from '@/lib/session';
import { LoadFailed } from '../States';
import { Part, Row, useSave, Waiting } from './Pieces';

const THEMES = [
  ['light', 'Light'],
  ['dark', 'Dark'],
  ['system', 'Same as this device'],
];

export default function Profile() {
  const { data: me, isError, refetch } = useMe();
  const { theme, setTheme } = useTheme();
  const { mutate, isPending } = useSave(saveName, { refresh: [['me']], failure: 'Your name was not saved. Try again in a moment.', done: 'Name saved' });

  const save = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (isPending) return;
    mutate(String(new FormData(event.currentTarget).get('name')).trim(), { onSuccess: savePerson });
  };

  if (isError && !me) return <LoadFailed what="Your profile" retry={refetch} />;
  return (
    <>
      <Part title="Profile">
        {me ? (
          <>
            <Row title="Name" note="Appears in the app and on nothing you share">
              <form onSubmit={save} className="flex w-full gap-2 sm:w-auto">
                <input
                  aria-label="Name"
                  name="name"
                  defaultValue={me.display_name ?? ''}
                  autoComplete="name"
                  required
                  minLength={2}
                  maxLength={50}
                  className="control h-11 min-w-0 flex-1 sm:w-72"
                />
                <button type="submit" aria-disabled={isPending} className="btn btn-main btn-small">
                  Save
                </button>
              </form>
            </Row>
            <Row title="Email" note={`Member since ${dayDate(me.created_at)}`}>
              <p className="text-ink [overflow-wrap:anywhere]">{me.email}</p>
            </Row>
          </>
        ) : (
          <Waiting what="your profile" />
        )}
      </Part>
      <Part title="Appearance">
        <Row title="Theme" note="Kept on this device only">
          <div role="group" aria-label="Theme" className="flex flex-wrap gap-1 max-sm:-ml-3">
            {THEMES.map(([value, name]) => (
              <button key={value} type="button" aria-pressed={theme === value} onClick={() => setTheme(value)} className="choice">
                {name}
              </button>
            ))}
          </div>
        </Row>
      </Part>
    </>
  );
}
