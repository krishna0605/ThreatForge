'use client';

import { useState } from 'react';
import { KeyRound, Plus, Trash2 } from 'lucide-react';
import { CopyButton } from '@/components/result/FileFacts';
import { createApiKey, deleteApiKey, useApiKeys, type ApiKey } from '@/lib/account';
import { apiUrl } from '@/lib/api';
import { dayDate, plural, shortDate } from '@/lib/format';
import Dialog, { ConfirmDialog } from '../Dialog';
import { RowsLoading } from '../ScanRows';
import { Blank, LoadFailed } from '../States';
import { Input, useSave } from './Pieces';

const LIFETIMES = [
  ['90', '90 days'],
  ['30', '30 days'],
  ['365', '1 year'],
  ['', 'No end date'],
];
const refresh = [['api-keys']];

const isOver = ({ expires_at }: ApiKey) => !!expires_at && new Date(expires_at) < new Date();

export default function ApiKeys() {
  const { data, isError, refetch } = useApiKeys();
  const [creating, setCreating] = useState(false);
  const [doomed, setDoomed] = useState<ApiKey | null>(null);
  const remove = useSave(deleteApiKey, { refresh, failure: 'The key was not deleted. Try again in a moment.', done: 'Key deleted' });

  if (isError && !data) return <LoadFailed what="Your API keys" retry={refetch} />;
  if (!data) return <RowsLoading rows={3} what="API keys" />;
  const { keys, most } = data;
  const newKey = (
    <button type="button" onClick={() => setCreating(true)} className="btn btn-main btn-small">
      <Plus size={18} strokeWidth={1.75} />
      New key
    </button>
  );
  return (
    <>
      {keys.length ? (
        <>
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-line p-5 md:px-7">
            <p className="max-w-[60ch]">Keys let your own programs scan files and read the results. Treat each one like a password.</p>
            {keys.length < most ? newKey : <p className="text-sm text-mute">You can have {plural(most, 'key')}. Delete one to create another.</p>}
          </div>
          <ul className="divide-y divide-line">
            {keys.map((key) => (
              <li key={key.id} className="flex items-center gap-4 px-5 py-4 md:px-7">
                <KeyRound size={20} strokeWidth={1.5} className="shrink-0 text-mute max-sm:hidden" />
                <div className="min-w-0 flex-1">
                  <p className="font-medium text-ink [overflow-wrap:anywhere]">{key.label}</p>
                  <p className="text-sm text-mute">
                    <span className="font-mono">{key.key_prefix}…</span>
                    {' · '}
                    {key.last_used_at ? `Last used ${shortDate(key.last_used_at)}` : 'Never used'}
                    {' · '}
                    {isOver(key) ? <span className="text-danger">Expired {dayDate(key.expires_at!)}</span> : key.expires_at ? `Works until ${dayDate(key.expires_at)}` : 'No end date'}
                  </p>
                </div>
                <button type="button" onClick={() => setDoomed(key)} aria-label={`Delete ${key.label}`} className="tool">
                  <Trash2 size={16} strokeWidth={1.75} />
                </button>
              </li>
            ))}
          </ul>
        </>
      ) : (
        <Blank icon={KeyRound} title="No API keys yet" text="A key lets your own programs scan files and read the results, without your password.">
          {newKey}
        </Blank>
      )}
      <Example />

      {creating && <NewKeyDialog onClose={() => setCreating(false)} />}
      {doomed && (
        <ConfirmDialog
          title="Delete this key?"
          action="Delete key"
          busy={remove.isPending}
          onConfirm={() => !remove.isPending && remove.mutate(doomed.id, { onSettled: () => setDoomed(null) })}
          onClose={() => setDoomed(null)}
        >
          Programs that use <span className="font-medium text-ink">{doomed.label}</span> stop working at once.
        </ConfirmDialog>
      )}
    </>
  );
}

function NewKeyDialog({ onClose }: { onClose: () => void }) {
  const [secret, setSecret] = useState('');
  const create = useSave(({ label, days }: { label: string; days: number | null }) => createApiKey(label, days), {
    refresh,
    failure: 'The key was not created. Try again in a moment.',
  });
  const submit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (create.isPending) return;
    const values = new FormData(event.currentTarget);
    create.mutate({ label: String(values.get('label')), days: Number(values.get('days')) || null }, { onSuccess: (key) => setSecret(key.secret) });
  };

  if (secret) {
    return (
      <Dialog title="Copy your new key" onClose={onClose}>
        <p className="mt-2">It is shown only this once. If you lose it, delete the key and create a new one.</p>
        <p className="mt-5 rounded-xl border border-line bg-soft p-4 font-mono text-sm text-ink [overflow-wrap:anywhere]">{secret}</p>
        <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
          <CopyButton text={secret} label="Copy key" />
          <button type="button" onClick={onClose} className="btn btn-main btn-small">
            I saved it
          </button>
        </div>
      </Dialog>
    );
  }
  return (
    <Dialog title="New API key" onClose={onClose}>
      <form onSubmit={submit} className="mt-4 space-y-4">
        <Input label="What is it for?" name="label" placeholder="Build server" required maxLength={60} autoFocus />
        <label className="block">
          <span className="mb-1.5 block font-medium text-ink">Works for</span>
          <select name="days" className="control w-full">
            {LIFETIMES.map(([days, name]) => (
              <option key={days} value={days}>
                {name}
              </option>
            ))}
          </select>
        </label>
        <div className="flex justify-end gap-3 pt-1">
          <button type="button" onClick={onClose} className="btn btn-quiet btn-small">
            Cancel
          </button>
          <button type="submit" aria-disabled={create.isPending} className="btn btn-main btn-small">
            Create key
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function Example() {
  const address = new URL(apiUrl('/scans'), window.location.origin).href;
  const command = `curl -H "X-API-Key: YOUR_KEY" -F "file=@sample.pdf" ${address}`;
  return (
    <div className="border-t border-line p-5 md:px-7">
      <h2 className="font-medium">Scan a file from a program</h2>
      <p className="mt-1 max-w-[68ch]">
        The answer contains the number of the scan. Add it to the same address to read the result.
      </p>
      <pre className="mt-3 overflow-x-auto rounded-xl border border-line bg-soft p-4 font-mono text-sm text-ink">{command}</pre>
      <div className="mt-3">
        <CopyButton text={command} label="Copy command" />
      </div>
    </div>
  );
}
