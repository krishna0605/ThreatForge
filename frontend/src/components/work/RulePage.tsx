'use client';

import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import { ArrowLeft, CircleAlert, CircleCheck, Copy, Trash2 } from 'lucide-react';
import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query';
import { SeverityTag } from '@/components/result/Findings';
import { ApiError } from '@/lib/api';
import {
  CATEGORIES,
  categoryName,
  ruleName,
  changeRule,
  checkRule,
  createRule,
  deleteRule,
  draftOf,
  SEVERITIES,
  STARTER,
  useRule,
  type Rule,
  type RuleDraft,
} from '@/lib/rules';
import type { Severity } from '@/lib/scans';
import { ConfirmDialog } from './Dialog';
import { reasonOf, say } from './Notice';
import type { RuleTextHandle } from './RuleText';
import { Blank, LoadFailed, PageTitle } from './States';
import TryRule from './TryRule';

const load = () => import('./RuleText');
const LoadedText = lazy(load);
// The editor is large, so it starts to load before the rule has arrived.
if (typeof window !== 'undefined') load().catch(() => {});

/** The editor. Until it is there, the text can already be read. */
function RuleText(props: React.ComponentProps<typeof LoadedText>) {
  const plain = (
    <pre className={`min-h-[26rem] overflow-hidden py-3 font-mono text-sm leading-[1.625rem] text-ink ${props.onChange ? 'pl-[60px]' : 'pl-[44px]'}`}>
      {props.value}
    </pre>
  );
  return (
    <Suspense fallback={plain}>
      <LoadedText {...props} />
    </Suspense>
  );
}

/** Writes a new rule, or a copy of another one. */
export function NewRule() {
  const from = useSearchParams().get('from');
  const { data: source, isError } = useRule(from);
  if (from && !source && !isError) return <Loading />;
  const start = source ? { ...draftOf(source), name: `${ruleName(source)} copy`, is_enabled: true } : STARTER;
  return <Editor key={from} start={start} place={from ? `copy-${from}` : 'new'} />;
}

export default function RulePage({ id }: { id: string }) {
  const { data: rule, error, refetch } = useRule(id);
  if (rule) return rule.is_builtin ? <BuiltIn rule={rule} /> : <Editor rule={rule} start={draftOf(rule)} place={rule.id} />;
  if (!error) return <Loading />;
  if (!(error instanceof ApiError && error.status === 404)) return <LoadFailed what="This rule" retry={refetch} />;
  return (
    <Blank alone icon={CircleAlert} title="This rule does not exist" text="It may have been deleted.">
      <Link href="/rules" className="btn btn-quiet btn-small">
        All rules
      </Link>
    </Blank>
  );
}

const Loading = () => <div role="status" aria-label="Loading the rule" className="waiting h-[32rem] rounded-2xl" />;

function Back() {
  return (
    <Link href="/rules" className="choice mb-3 -ml-3">
      <ArrowLeft size={16} strokeWidth={1.75} />
      All rules
    </Link>
  );
}

function BuiltIn({ rule }: { rule: Rule }) {
  return (
    <>
      <Back />
      <PageTitle title={ruleName(rule)} note={rule.description ?? undefined}>
        <Link href={`/rules/new?from=${rule.id}`} className="btn btn-main btn-small">
          <Copy size={16} strokeWidth={1.75} />
          Make a copy
        </Link>
      </PageTitle>
      <p className="mb-5 flex flex-wrap items-center gap-x-3 gap-y-2">
        <SeverityTag severity={rule.severity ?? 'info'} />
        <span>{categoryName(rule.category)}</span>
        <span>Built in and used in every scan. Make a copy to change it.</span>
      </p>
      <div className="panel overflow-hidden">
        <RuleText label="Rule text" value={rule.rule_content} />
      </div>
    </>
  );
}

const CHECK_AFTER_MS = 500;

/** Checks the text shortly after the last change. */
function useCheck(text: string) {
  const [settled, setSettled] = useState(text);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(text), CHECK_AFTER_MS);
    return () => clearTimeout(timer);
  }, [text]);
  const { data, isError } = useQuery({
    queryKey: ['rule-check', settled],
    queryFn: () => checkRule(settled),
    enabled: !!settled.trim(),
    staleTime: Infinity,
    placeholderData: keepPreviousData,
  });
  const check = settled.trim() ? data : undefined;
  const remarks = [
    ...(check?.errors ?? []).map((remark) => ({ ...remark, bad: true })),
    ...(check?.warnings ?? []).map((remark) => ({ ...remark, bad: false })),
  ];
  return { check, remarks, isError };
}

function readDraft(key: string): RuleDraft | null {
  try {
    return JSON.parse(sessionStorage.getItem(key) ?? 'null');
  } catch {
    return null;
  }
}

function Editor({ rule, start, place }: { rule?: Rule; start: RuleDraft; place: string }) {
  const key = `rule-draft:${place}`;
  const router = useRouter();
  const client = useQueryClient();
  const textRef = useRef<RuleTextHandle>(null);
  const nameRef = useRef<HTMLInputElement>(null);
  const [saved, setSaved] = useState(start);
  // Text that was not saved survives a visit to another page.
  const [restored, setRestored] = useState(() => readDraft(key));
  const [draft, setDraft] = useState(restored ?? start);
  const [busy, setBusy] = useState(false);
  const [asking, setAsking] = useState(false);
  const { check, remarks, isError } = useCheck(draft.rule_content);

  const written = JSON.stringify(draft);
  const dirty = written !== JSON.stringify(saved);
  const change = (changes: Partial<RuleDraft>) => setDraft((before) => ({ ...before, ...changes }));

  useEffect(() => {
    if (!dirty) return sessionStorage.removeItem(key);
    sessionStorage.setItem(key, written);
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [dirty, key, written]);

  const discard = () => {
    setDraft(saved);
    setRestored(null);
  };

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    if (busy) return;
    if (!draft.name.trim()) {
      say('Give the rule a name first.', true);
      return nameRef.current?.focus();
    }
    setBusy(true);
    try {
      const stored = rule ? await changeRule(rule.id, draft) : await createRule(draft);
      client.setQueryData(['rules', stored.id], stored);
      client.invalidateQueries({ queryKey: ['rules'], exact: true });
      setSaved(draftOf(stored));
      setDraft(draftOf(stored));
      setRestored(null);
      say(stored.is_enabled ? 'Rule saved. New scans use it.' : 'Rule saved. It is turned off.');
      if (!rule) {
        sessionStorage.removeItem(key);
        router.replace(`/rules/${stored.id}`);
      }
    } catch (error) {
      say(reasonOf(error, 'The rule was not saved. Try again in a moment.'), true);
    }
    setBusy(false);
  };

  const remove = async () => {
    if (busy || !rule) return;
    setBusy(true);
    try {
      await deleteRule(rule.id);
      sessionStorage.removeItem(key);
      say('Rule deleted');
      client.removeQueries({ queryKey: ['rules', rule.id] });
      client.invalidateQueries({ queryKey: ['rules'], exact: true });
      router.replace('/rules');
    } catch (error) {
      say(reasonOf(error, 'The rule was not deleted. Try again in a moment.'), true);
      setBusy(false);
    }
  };

  return (
    <form onSubmit={save}>
      <Back />
      <PageTitle title={rule ? saved.name : 'New rule'} note={rule ? undefined : 'Describe a pattern once, and every new scan looks for it'}>
        {rule && (
          <button type="button" onClick={() => setAsking(true)} aria-label="Delete rule" className="btn btn-quiet btn-small text-danger">
            <Trash2 size={16} strokeWidth={1.75} />
            Delete
          </button>
        )}
        <button type="submit" aria-disabled={busy || (!!rule && !dirty)} className="btn btn-main btn-small">
          {rule ? 'Save changes' : 'Save rule'}
        </button>
      </PageTitle>

      {restored && dirty && (
        <p role="status" className="mb-4 flex flex-wrap items-center gap-x-3 rounded-[10px] bg-tint px-4 py-2 text-ink">
          Your unsaved changes are back.
          <button type="button" onClick={discard} className="font-medium text-accent underline underline-offset-4">
            Discard them
          </button>
        </p>
      )}

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_340px]">
        <div className="panel overflow-hidden focus-within:border-accent">
          <RuleText label="Rule text" value={draft.rule_content} onChange={(rule_content) => change({ rule_content })} remarks={remarks} handle={textRef} />
          <div role="status" className="border-t border-line px-5 py-3">
            {isError && !check ? (
              <p>The rule could not be checked right now. It is checked again when you save it.</p>
            ) : !check ? (
              <p>Checking the rule</p>
            ) : (
              <>
                {check.valid && (
                  <p className="flex items-center gap-2 text-ink">
                    <CircleCheck size={18} strokeWidth={1.75} className="shrink-0 text-good" />
                    This rule works
                  </p>
                )}
                <ul className="space-y-1">
                  {remarks.map(({ line, message, bad }, index) => (
                    <li key={index} className="flex items-start gap-2">
                      <CircleAlert size={18} strokeWidth={1.75} className={`mt-[3px] shrink-0 ${bad ? 'text-danger' : 'text-caution'}`} />
                      <span className="min-w-0 [overflow-wrap:anywhere]">
                        {line && (
                          <button type="button" onClick={() => textRef.current?.goTo(line)} className="mr-2 font-medium text-accent underline underline-offset-4">
                            Line {line}
                          </button>
                        )}
                        {message}
                      </span>
                    </li>
                  ))}
                </ul>
              </>
            )}
          </div>
        </div>

        <div className="space-y-5">
          <section className="panel space-y-4 p-5" aria-label="Details">
            <label className="block">
              <span className="mb-1.5 block font-medium text-ink">Name</span>
              <input ref={nameRef} value={draft.name} maxLength={100} onChange={(event) => change({ name: event.target.value })} className="control w-full" />
            </label>
            <label className="block">
              <span className="mb-1.5 block font-medium text-ink">Severity of a match</span>
              <select value={draft.severity} onChange={(event) => change({ severity: event.target.value as Severity })} className="control w-full">
                {SEVERITIES.map(([value, name]) => (
                  <option key={value} value={value}>
                    {name}
                  </option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="mb-1.5 block font-medium text-ink">Category</span>
              <select value={draft.category} onChange={(event) => change({ category: event.target.value })} className="control w-full">
                {CATEGORIES.map(([value, name]) => (
                  <option key={value} value={value}>
                    {name}
                  </option>
                ))}
              </select>
            </label>
            {rule && (
              <label className="flex cursor-pointer items-center justify-between gap-4 pt-1">
                <span className="font-medium text-ink">Use in new scans</span>
                <input type="checkbox" role="switch" checked={draft.is_enabled} onChange={(event) => change({ is_enabled: event.target.checked })} className="switch" />
              </label>
            )}
          </section>
          <TryRule content={draft.rule_content} />
        </div>
      </div>

      {asking && rule && (
        <ConfirmDialog title="Delete this rule?" action="Delete rule" busy={busy} onConfirm={remove} onClose={() => setAsking(false)}>
          New scans will no longer look for <span className="font-medium text-ink">{saved.name}</span>. Earlier results stay as they are.
        </ConfirmDialog>
      )}
    </form>
  );
}
