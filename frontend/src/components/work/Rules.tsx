'use client';

import Link from 'next/link';
import { useState } from 'react';
import { Braces, Bug, ChevronRight, Network, Package, Plus, ScanSearch, Search, type LucideIcon } from 'lucide-react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { SeverityTag } from '@/components/result/Findings';
import { plural } from '@/lib/format';
import { categoryName, changeRule, ruleName, useRules, type RuleRow } from '@/lib/rules';
import { reasonOf, say } from './Notice';
import { RowsLoading } from './ScanRows';
import { Blank, LoadFailed, PageTitle } from './States';

const GROUPS = [
  ['all', 'All rules'],
  ['own', 'Your rules'],
  ['built-in', 'Built in'],
  ['off', 'Turned off'],
];

function belongs(rule: RuleRow, group: string) {
  if (group === 'own') return !rule.is_builtin;
  if (group === 'built-in') return rule.is_builtin;
  return group === 'all' || !rule.is_enabled;
}

export default function Rules() {
  const { data: rules, isError, refetch } = useRules();
  const [text, setText] = useState('');
  const [group, setGroup] = useState('all');

  const words = text.toLowerCase().split(/\s+/).filter(Boolean);
  const shown = rules?.filter((rule) => {
    const about = `${ruleName(rule)} ${rule.name} ${rule.description ?? ''} ${categoryName(rule.category)}`.toLowerCase();
    return belongs(rule, group) && words.every((word) => about.includes(word));
  });
  const clear = () => {
    setText('');
    setGroup('all');
  };

  return (
    <>
      <PageTitle title="Rules" note="YARA patterns that every scan looks for in your files">
        <Link href="/rules/new" className="btn btn-main btn-small">
          <Plus size={18} strokeWidth={1.75} />
          New rule
        </Link>
      </PageTitle>

      <section className="panel sheet" aria-label="Rules">
        <div className="flex flex-wrap gap-2 pb-4">
          <label className="relative mr-auto min-w-0 flex-1 basis-60 sm:max-w-[360px]">
            <Search size={16} strokeWidth={1.75} className="absolute top-1/2 left-3 -translate-y-1/2 text-mute" />
            <input
              type="search"
              value={text}
              onChange={(event) => setText(event.target.value)}
              placeholder="Name or description"
              aria-label="Search rules"
              className="control w-full pl-9"
            />
          </label>
          <select aria-label="Show" value={group} onChange={(event) => setGroup(event.target.value)} className="control">
            {GROUPS.map(([key, name]) => (
              <option key={key} value={key}>
                {name}
              </option>
            ))}
          </select>
        </div>

        {isError && !rules ? (
          <LoadFailed what="Your rules" retry={refetch} />
        ) : !shown ? (
          <RowsLoading rows={5} what="rules" />
        ) : shown.length ? (
          <>
            <div aria-hidden className={`border-b border-line pb-3 text-[0.8125rem] text-mute max-md:hidden ${COLUMNS}`}>
              <span>Rule</span>
              <span>Severity</span>
              <span>In new scans</span>
            </div>
            <ul className="divide-y divide-line">
              {shown.map((rule) => (
                <Row key={rule.id} rule={rule} />
              ))}
            </ul>
          </>
        ) : words.length || group !== 'own' ? (
          <Blank icon={Search} title="Nothing matches" text="Try another word, or show all rules.">
            <button type="button" onClick={clear} className="btn btn-quiet btn-small">
              Show all rules
            </button>
          </Blank>
        ) : (
          <Blank icon={Braces} title="No rules of your own yet" text="Write one from scratch, or open a built-in rule and copy it.">
            <Link href="/rules/new" className="btn btn-main btn-small">
              New rule
            </Link>
          </Blank>
        )}
      </section>
    </>
  );
}

const COLUMNS = 'grid items-center gap-x-4 px-1.5 max-sm:px-0 grid-cols-[minmax(0,1fr)_auto] md:grid-cols-[minmax(0,1fr)_104px_112px]';
const ICONS: Record<string, LucideIcon> = { malware: Bug, network: Network, suspicious: ScanSearch, packer: Package };

function Row({ rule }: { rule: RuleRow }) {
  const Icon = ICONS[rule.category ?? ''] ?? Braces;
  return (
    <li className={`relative py-3.5 hover:bg-tint/60 ${COLUMNS}`}>
      <div className={`flex min-w-0 items-center gap-3.5 ${rule.is_builtin ? '' : 'max-md:row-span-2'}`}>
        <span className="stamp max-sm:hidden">
          <Icon size={20} strokeWidth={1.75} />
        </span>
        <div className="min-w-0">
          <Link href={`/rules/${rule.id}`} className="block font-medium text-ink [overflow-wrap:anywhere] after:absolute after:inset-0">
            {ruleName(rule)}
          </Link>
          {rule.description && <p className="line-clamp-2 max-w-[72ch]">{rule.description}</p>}
          <p className="text-[0.8125rem] leading-5 text-mute">
            {categoryName(rule.category)}
            {rule.rule_count > 1 && ` · ${plural(rule.rule_count, 'rule')} inside`}
            {rule.is_builtin && ' · Built in'}
          </p>
        </div>
      </div>
      <div className="max-md:self-start max-md:justify-self-end">
        <SeverityTag severity={rule.severity ?? 'info'} />
      </div>
      {rule.is_builtin ? (
        <span className="flex items-center justify-between text-mute max-md:hidden">
          Always on
          <ChevronRight size={18} strokeWidth={1.75} />
        </span>
      ) : (
        <div className="max-md:justify-self-end">
          <OnSwitch rule={rule} />
        </div>
      )}
    </li>
  );
}

function OnSwitch({ rule }: { rule: RuleRow }) {
  const client = useQueryClient();
  const { mutate, isPending, variables } = useMutation({
    mutationFn: (is_enabled: boolean) => changeRule(rule.id, { is_enabled }),
    onError: (error) => say(reasonOf(error, 'The rule was not changed. Try again in a moment.'), true),
    onSettled: () => client.invalidateQueries({ queryKey: ['rules'] }),
  });
  const on = isPending ? variables : rule.is_enabled;
  return (
    <label className="relative z-10 -m-3 inline-flex cursor-pointer items-center gap-2.5 p-3">
      <input
        type="checkbox"
        role="switch"
        checked={on}
        onChange={(event) => mutate(event.target.checked)}
        aria-label={`Use ${ruleName(rule)} in new scans`}
        className="switch"
      />
      <span className={on ? 'text-good' : 'text-mute'}>{on ? 'On' : 'Off'}</span>
    </label>
  );
}
