'use client';

import { useId } from 'react';
import { useMutation, useQueryClient, type QueryKey } from '@tanstack/react-query';
import { reasonOf, say } from '../Notice';

/** One subject on a settings page: what it is about on the left, the controls on the right. */
export function Part({ title, note, children }: { title: string; note?: React.ReactNode; children: React.ReactNode }) {
  const id = useId();
  return (
    <section aria-labelledby={id} className="grid gap-x-12 gap-y-4 border-t border-line p-5 first:border-t-0 md:p-7 lg:grid-cols-[260px_minmax(0,1fr)]">
      <div>
        <h2 id={id} className="font-medium">
          {title}
        </h2>
        {note && <p className="mt-1 max-w-[60ch] text-sm">{note}</p>}
      </div>
      <div className="min-w-0">{children}</div>
    </section>
  );
}

type InputProps = Omit<React.ComponentProps<'input'>, 'id' | 'className'> & { label: string; hint?: string };

export function Input({ label, hint, ...input }: InputProps) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block font-medium text-ink">
        {label}
      </label>
      <input {...input} id={id} aria-describedby={hint ? `${id}-hint` : undefined} className="control w-full read-only:bg-soft" />
      {hint && (
        <p id={`${id}-hint`} className="mt-1.5 text-sm text-mute">
          {hint}
        </p>
      )}
    </div>
  );
}

interface SwitchProps {
  label: string;
  note?: string;
  on: boolean;
  disabled?: boolean;
  onChange: (on: boolean) => void;
}

export function SwitchRow({ label, note, on, disabled, onChange }: SwitchProps) {
  const id = useId();
  return (
    <div className={ROW}>
      <label htmlFor={id} className={`flex-1 ${disabled ? 'opacity-60' : 'cursor-pointer'}`}>
        <span id={`${id}-label`} className="block font-medium text-ink">
          {label}
        </span>
        {note && (
          <span id={`${id}-note`} className="block max-w-[64ch]">
            {note}
          </span>
        )}
      </label>
      <input
        id={id}
        type="checkbox"
        role="switch"
        aria-labelledby={`${id}-label`}
        aria-describedby={note ? `${id}-note` : undefined}
        checked={on}
        disabled={disabled}
        onChange={(event) => onChange(event.target.checked)}
        className="switch cursor-pointer disabled:cursor-default disabled:opacity-50"
      />
    </div>
  );
}

export const Waiting = ({ what }: { what: string }) => <div role="status" aria-label={`Loading ${what}`} className="waiting my-4 h-16 rounded-[10px]" />;

/** Saves something, says how it went, and loads the shown values again. */
export function useSave<T, R>(work: (value: T) => Promise<R>, { refresh, failure, done }: {
  refresh: QueryKey[];
  failure: string;
  done?: string | ((result: R) => string);
}) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: work,
    onSuccess: (result) => done && say(typeof done === 'string' ? done : done(result)),
    onError: (error) => say(reasonOf(error, failure), true),
    onSettled: () => Promise.all(refresh.map((queryKey) => client.invalidateQueries({ queryKey }))),
  });
}
