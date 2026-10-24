'use client';

import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { plural } from '@/lib/format';
import { readable, tryRule, type RuleMatch } from '@/lib/rules';
import { reasonOf } from './Notice';

const SHOWN_PLACES = 5;

/** Tries a rule on some text or on a file. Nothing is saved. */
export default function TryRule({ content }: { content: string }) {
  const [on, setOn] = useState<'text' | 'file'>('text');
  const [text, setText] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const { mutate, data, error, isPending, reset } = useMutation({ mutationFn: (sample: File | string) => tryRule(content, sample) });

  const sample = on === 'file' ? file : text;
  const choose = (kind: 'text' | 'file') => {
    setOn(kind);
    reset();
  };

  return (
    <section aria-labelledby="try-rule" className="panel p-5">
      <div className="flex items-center justify-between gap-3">
        <h2 id="try-rule" className="font-medium">
          Try it
        </h2>
        <div role="group" aria-label="Try it on" className="-mr-2 flex gap-1">
          {(['text', 'file'] as const).map((kind) => (
            <button key={kind} type="button" aria-pressed={on === kind} onClick={() => choose(kind)} className="choice h-8">
              {kind === 'text' ? 'Text' : 'File'}
            </button>
          ))}
        </div>
      </div>

      {on === 'text' ? (
        <textarea
          rows={4}
          value={text}
          onChange={(event) => setText(event.target.value)}
          aria-label="Text to try the rule on"
          placeholder="Paste text the rule should find"
          spellCheck={false}
          className="control mt-3 h-auto w-full py-2 font-mono text-sm"
        />
      ) : (
        <label className="mt-3 block">
          <span className="mb-1.5 block text-sm">Up to 10 MB. The file is read once and not kept.</span>
          <input
            type="file"
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
            className="w-full text-sm file:mr-3 file:h-9 file:cursor-pointer file:rounded-[10px] file:border file:border-solid file:border-line file:bg-surface file:px-3 file:font-medium file:text-ink"
          />
        </label>
      )}

      <button
        type="button"
        onClick={() => sample && !isPending && mutate(sample)}
        aria-disabled={!sample || isPending}
        className="btn btn-quiet btn-small mt-3 w-full"
      >
        {isPending ? 'Looking' : 'Try the rule'}
      </button>

      <div role="status" className="mt-3 empty:hidden">
        {error && <p className="text-danger">{reasonOf(error, 'The rule could not be tried. Try again in a moment.')}</p>}
        {data && !data.matches.length && <p>No match. The rule would stay silent here.</p>}
        {data?.matches.map((match) => <Match key={match.rule_name} match={match} />)}
      </div>
    </section>
  );
}

function Match({ match: { rule_name, places } }: { match: RuleMatch }) {
  return (
    <div className="mt-3 first:mt-0">
      <p className="text-ink [overflow-wrap:anywhere]">
        <span className="font-medium">{rule_name}</span> matches
        {places.length > 0 && ` in ${plural(places.length, 'place')}`}
      </p>
      <ul className="mt-1.5 space-y-1 text-sm">
        {places.slice(0, SHOWN_PLACES).map(({ offset, identifier, data }) => (
          <li key={`${identifier}-${offset}`} className="flex gap-3">
            <span className="shrink-0 text-mute tabular-nums">Byte {offset.toLocaleString()}</span>
            <code title={identifier} className="truncate font-mono text-ink">
              {readable(data)}
            </code>
          </li>
        ))}
      </ul>
      {places.length > SHOWN_PLACES && <p className="mt-1 text-sm text-mute">and {places.length - SHOWN_PLACES} more</p>}
    </div>
  );
}
