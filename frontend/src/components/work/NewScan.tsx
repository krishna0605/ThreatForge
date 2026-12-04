'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import { History, LoaderCircle, ScanLine, Upload, X } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { ACCEPTED, KIND_LABELS, kindByName, kindOf, refusal, type FileKind } from '@/lib/fileKind';
import { fileSize, plural } from '@/lib/format';
import { uploadScan } from '@/lib/scans';
import { reasonOf } from './Notice';
import { FileIcon } from './ScanRows';
import { PageTitle } from './States';

interface Entry {
  key: number;
  file: File;
  kind: FileKind;
  state: 'ready' | 'sending' | 'sent' | 'failed';
  part: number;
  problem: string;
  scanId?: string;
}

const MOST_FILES = 10;
const CHECKS: { option: string; name: string; about: string; kinds?: FileKind[] }[] = [
  { option: 'enable_yara', name: 'Detection rules', about: 'Looks for known patterns' },
  { option: 'enable_entropy', name: 'Randomness', about: 'Shows packed or encrypted contents' },
  { option: 'enable_pe', name: 'Program structure', about: 'For Windows programs', kinds: ['program'] },
  { option: 'enable_ml', name: 'Malware model', about: 'For Windows programs', kinds: ['program'] },
  { option: 'enable_stego', name: 'Hidden data', about: 'For images', kinds: ['image'] },
  { option: 'enable_pcap', name: 'Network traffic', about: 'For network captures', kinds: ['capture'] },
];
const RULES = [
  ['all', 'All rules'],
  ['builtin', 'Built-in'],
  ['mine', 'Mine'],
];

let nextKey = 0;

export default function NewScan() {
  const router = useRouter();
  const client = useQueryClient();
  const inputRef = useRef<HTMLInputElement>(null);
  const [entries, setEntries] = useState<Entry[]>([]);
  const [off, setOff] = useState<Set<string>>(new Set());
  const [rules, setRules] = useState('all');
  const [over, setOver] = useState(false);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState('');

  const waiting = entries.filter(({ state, problem }) => state === 'ready' || (state === 'failed' && !refusalOf(problem)));
  const kinds = new Set(entries.filter(({ state }) => state !== 'failed').map(({ kind }) => kind));
  const applies = (needed?: FileKind[]) => !needed || !kinds.size || needed.some((kind) => kinds.has(kind));

  useEffect(() => {
    if (!busy) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [busy]);

  const patch = (key: number, changes: Partial<Entry>) =>
    setEntries((before) => before.map((entry) => (entry.key === key ? { ...entry, ...changes } : entry)));

  const add = (files: FileList | null) => {
    if (!files || busy) return;
    const known = new Set(entries.map(({ file }) => `${file.name}/${file.size}/${file.lastModified}`));
    const fresh = Array.from(files).filter((file) => !known.has(`${file.name}/${file.size}/${file.lastModified}`));
    const room = MOST_FILES - entries.length;
    setNote(fresh.length > room ? `Up to ${MOST_FILES} files fit in one go, so some were left out.` : '');
    const added = fresh.slice(0, room).map((file): Entry => {
      const problem = refusal(file);
      return { key: nextKey++, file, kind: kindByName(file.name), state: problem ? 'failed' : 'ready', part: 0, problem };
    });
    setEntries([...entries, ...added]);
    added.forEach(({ key, file }) => kindOf(file).then((kind) => patch(key, { kind }), () => {}));
  };

  const start = async () => {
    if (busy || !waiting.length) return;
    setBusy(true);
    const options: Record<string, string> = { yara_ruleset: rules };
    CHECKS.forEach(({ option }) => (options[option] = String(!off.has(option))));
    const started: string[] = entries.flatMap(({ scanId }) => scanId ?? []);
    let failed = false;
    // One after another: the server has little memory to spare.
    for (const { key, file } of waiting) {
      patch(key, { state: 'sending', part: 0, problem: '' });
      try {
        const scanId = await uploadScan(file, options, (part) => patch(key, { part }));
        started.push(scanId);
        patch(key, { state: 'sent', scanId });
      } catch (error) {
        failed = true;
        patch(key, { state: 'failed', problem: reasonOf(error, 'The upload did not go through. Try again.') });
      }
    }
    setBusy(false);
    client.invalidateQueries({ queryKey: ['scans'] });
    client.invalidateQueries({ queryKey: ['overview'] });
    if (!failed && started.length) router.push(started.length === 1 ? `/scans/${started[0]}` : '/scans');
  };

  const flip = (option: string) =>
    setOff((before) => {
      const next = new Set(before);
      if (!next.delete(option)) next.add(option);
      return next;
    });

  return (
    <>
      <PageTitle title="New scan" note="Files are deleted after the scan, or within about an hour if a check has to be repeated">
        <Link href="/scans" className="btn btn-quiet btn-small">
          <History size={17} strokeWidth={1.75} />
          All scans
        </Link>
      </PageTitle>

      <div className="panel px-[clamp(16px,2.35vw,32px)] py-[clamp(18px,2.2vw,28px)]">
        <section aria-label="Files">
          <div
            onDragOver={(event) => {
              event.preventDefault();
              setOver(true);
            }}
            onDragLeave={(event) => !event.currentTarget.contains(event.relatedTarget as Node) && setOver(false)}
            onDrop={(event) => {
              event.preventDefault();
              setOver(false);
              add(event.dataTransfer.files);
            }}
            className={`flex flex-col items-center rounded-2xl border border-dashed px-6 text-center transition-colors ${entries.length ? 'py-7' : 'py-14'} ${over ? 'border-accent bg-tint' : 'border-mute/40 bg-tint/40'}`}
          >
            <span className="stamp size-14 rounded-2xl bg-surface">
              <Upload size={24} strokeWidth={1.75} />
            </span>
            <p className="mt-4 text-lg font-semibold tracking-[-0.02em] text-ink">{over ? 'Drop to add' : 'Drop files here'}</p>
            <p className="mt-1 max-w-[52ch]">Programs, documents, images, archives, scripts and network captures, up to 50 MB each</p>
            <button type="button" onClick={() => inputRef.current?.click()} disabled={busy} className="btn btn-quiet btn-small mt-5 bg-surface">
              Choose files
            </button>
            <input
              ref={inputRef}
              type="file"
              multiple
              accept={ACCEPTED}
              aria-label="Files to scan"
              className="hidden"
              onChange={(event) => {
                add(event.target.files);
                event.target.value = '';
              }}
            />
          </div>
          {entries.length > 0 && (
            <ul aria-label="Chosen files" className="mt-4 grid gap-3 md:grid-cols-2">
              {entries.map((entry) => (
                <FileRow key={entry.key} entry={entry} busy={busy} onRemove={() => setEntries(entries.filter(({ key }) => key !== entry.key))} />
              ))}
            </ul>
          )}
          <p role="status" className="mt-3 empty:hidden">
            {note}
          </p>
        </section>

        <section className="panel p-5" aria-label="Options">
          <fieldset disabled={busy}>
            <legend className="heading">What to check</legend>
            <div className="mt-3 divide-y divide-line">
              {CHECKS.map(({ option, name, about, kinds: needed }) => {
                const fits = applies(needed);
                return (
                  <label key={option} className={`flex items-center gap-4 py-2.5 ${fits ? 'cursor-pointer' : 'opacity-55'}`}>
                    <span className="flex-1">
                      <span className="block font-medium text-ink">{name}</span>
                      <span className="block text-sm">{fits ? about : 'Not needed for these files'}</span>
                    </span>
                    <input
                      type="checkbox"
                      role="switch"
                      checked={fits && !off.has(option)}
                      disabled={!fits}
                      onChange={() =>
                        setOff((before) => {
                          const next = new Set(before);
                          if (!next.delete(option)) next.add(option);
                          return next;
                        })
                      }
                      className="switch"
                    />
                  </label>
                );
              })}
            </div>
          </fieldset>
          {!off.has('enable_yara') && (
            <fieldset disabled={busy} className="mt-4 border-t border-line pt-4">
              <legend className="float-left mb-2 w-full font-medium text-ink">Which rules</legend>
              <div className="clear-both flex rounded-[10px] border border-line p-1">
                {RULES.map(([key, label]) => (
                  <label key={key} className="flex-1 cursor-pointer rounded-md py-1.5 text-center has-checked:bg-tint has-checked:font-medium has-checked:text-accent has-focus-visible:outline-2 has-focus-visible:outline-accent">
                    <input type="radio" name="rules" value={key} checked={rules === key} onChange={() => setRules(key)} className="sr-only" />
                    {label}
                  </label>
                ))}
              </div>
              <Link href="/rules" className="link mt-3 text-sm">
                See the rules
              </Link>
            </fieldset>
          )}
          <button type="button" onClick={start} disabled={!waiting.length || busy} className="btn btn-main mt-5 w-full disabled:cursor-default disabled:bg-soft disabled:text-mute disabled:shadow-none">
            {busy && <LoaderCircle size={18} strokeWidth={2} className="animate-spin" />}
            {busy ? 'Uploading' : waiting.length > 1 ? `Scan ${plural(waiting.length, 'file')}` : 'Start scan'}
          </button>
        </section>
      </div>
    </>
  );
}

/** Whether a problem lies in the file itself, so trying again would not help. */
const refusalOf = (problem: string) => /cannot be scanned|is empty|larger than/.test(problem);

function FileRow({ entry: { file, kind, state, part, problem }, busy, onRemove }: { entry: Entry; busy: boolean; onRemove: () => void }) {
  const percent = Math.round(part * 100);
  return (
    <li className="flex items-center gap-3 py-3">
      <FileIcon kind={kind} />
      <div className="min-w-0 flex-1">
        <p className="truncate font-medium text-ink">{file.name}</p>
        <p className={`text-sm ${problem ? 'text-danger' : 'text-mute'}`}>
          {problem || `${KIND_LABELS[kind]} · ${fileSize(file.size)}`}
        </p>
        {state === 'sending' && (
          <div role="progressbar" aria-label={`Uploading ${file.name}`} aria-valuenow={percent} className="mt-2 h-1 overflow-hidden rounded-full bg-line">
            <span className="block h-full origin-left bg-accent transition-transform" style={{ transform: `scaleX(${part})` }} />
          </div>
        )}
      </div>
      {state === 'sending' && <span className="text-mute tabular-nums">{percent === 100 ? 'Starting' : `${percent}%`}</span>}
      {state === 'sent' && <span className="text-good">Started</span>}
      {!busy && state !== 'sent' && (
        <button type="button" onClick={onRemove} aria-label={`Remove ${file.name}`} className="tool">
          <X size={18} strokeWidth={1.75} />
        </button>
      )}
    </li>
  );
}
