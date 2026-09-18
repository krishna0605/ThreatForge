'use client';

import { useId, useState } from 'react';
import { Eye, EyeOff } from 'lucide-react';

type Props = Omit<React.ComponentProps<'input'>, 'id' | 'className'> & {
  label: string;
  hint?: string;
  aside?: React.ReactNode;
  invalid?: boolean;
};

export default function Field({ label, hint, aside, invalid, type = 'text', ...input }: Props) {
  const id = useId();
  const [shown, setShown] = useState(false);
  const secret = type === 'password';
  return (
    <div>
      <div className="mb-2 flex items-baseline justify-between gap-4">
        <label htmlFor={id} className="text-[0.9375rem] font-medium text-ink">
          {label}
        </label>
        {aside}
      </div>
      <div className="relative">
        <input
          {...input}
          id={id}
          type={secret && shown ? 'text' : type}
          aria-invalid={invalid || undefined}
          aria-describedby={hint ? `${id}-hint` : undefined}
          className={`h-12 w-full rounded-[10px] border border-line bg-surface px-3.5 text-base text-ink transition-colors placeholder:text-mute hover:border-mute focus:border-accent focus:outline-3 focus:outline-offset-0 focus:outline-accent/20 aria-invalid:border-danger ${secret ? 'pr-12' : ''}`}
        />
        {secret && (
          <button
            type="button"
            onClick={() => setShown(!shown)}
            aria-label={shown ? 'Hide password' : 'Show password'}
            className="absolute top-1 right-1 grid size-10 place-items-center rounded-lg text-mute hover:text-ink"
          >
            {shown ? <EyeOff size={18} strokeWidth={1.75} /> : <Eye size={18} strokeWidth={1.75} />}
          </button>
        )}
      </div>
      {hint && (
        <p id={`${id}-hint`} className="mt-2 text-sm text-mute">
          {hint}
        </p>
      )}
    </div>
  );
}
