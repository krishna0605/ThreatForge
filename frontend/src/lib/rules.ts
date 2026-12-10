/** Everything the app asks the backend about detection rules. */
import { queryOptions, useQuery } from '@tanstack/react-query';
import { apiDelete, apiPost, apiPut, apiUpload } from './api';
import { ask } from './ask';
import type { Severity } from './scans';

export interface RuleRow {
  id: string;
  name: string;
  category: string | null;
  severity: Severity | null;
  is_enabled: boolean;
  is_builtin: boolean;
  created_at: string;
  updated_at: string | null;
  /** Both are read from the text of the rule. */
  description: string | null;
  rule_count: number;
}

export interface Rule extends RuleRow {
  rule_content: string;
}

/** The parts of a rule that a person writes. */
export type RuleDraft = Pick<Rule, 'name' | 'rule_content' | 'is_enabled'> & { category: string; severity: Severity };

export interface Remark {
  line: number | null;
  message: string;
}

export interface RuleCheck {
  valid: boolean;
  errors: Remark[];
  warnings: Remark[];
  names: string[];
}

export interface RuleMatch {
  rule_name: string;
  /** `data` holds the matching bytes as hex digits. */
  places: { offset: number; identifier: string; data: string }[];
}

export const CATEGORIES: [string, string][] = [
  ['malware', 'Malware'],
  ['network', 'Network'],
  ['suspicious', 'Suspicious'],
  ['packer', 'Packed programs'],
  ['custom', 'Other'],
];
export const SEVERITIES: [Severity, string][] = [
  ['critical', 'Critical'],
  ['high', 'High'],
  ['medium', 'Medium'],
  ['low', 'Low'],
];
/** Built-in rules are named after their file, such as "common_packers". */
export const ruleName = ({ name, is_builtin }: Pick<RuleRow, 'name' | 'is_builtin'>) =>
  is_builtin
    ? (name.charAt(0).toUpperCase() + name.slice(1)).replaceAll('_', ' ').replace(/\bupx\b/i, 'UPX').replace(/\biocs\b/i, 'IOCs')
    : name;
export const categoryName = (category: string | null) => CATEGORIES.find(([key]) => key === category)?.[1] ?? 'Other';

export const STARTER: RuleDraft = {
  name: '',
  category: 'custom',
  severity: 'medium',
  is_enabled: true,
  rule_content: `rule my_first_rule
{
    meta:
        description = "Says what this rule looks for"

    strings:
        $text = "text to look for" nocase

    condition:
        $text
}
`,
};

export const draftOf = (rule: Rule): RuleDraft => ({
  name: rule.name,
  category: CATEGORIES.some(([key]) => key === rule.category) ? rule.category! : 'custom',
  severity: SEVERITIES.some(([key]) => key === rule.severity) ? rule.severity! : 'medium',
  is_enabled: rule.is_enabled,
  rule_content: rule.rule_content,
});

export const rulesQuery = queryOptions({ queryKey: ['rules'], ...ask('/rules', ({ rules }: { rules: RuleRow[] }) => rules) });
export const useRules = () => useQuery(rulesQuery);

export const ruleQuery = (id: string) =>
  queryOptions({ queryKey: ['rules', id], ...ask(`/rules/${encodeURIComponent(id)}`, ({ rule }: { rule: Rule }) => rule) });
export const useRule = (id?: string | null) => useQuery({ ...ruleQuery(id ?? ''), enabled: !!id });

export const createRule = (draft: RuleDraft) => apiPost<{ rule: Rule }>('/rules', draft).then(({ rule }) => rule);
export const changeRule = (id: string, changes: Partial<RuleDraft>) =>
  apiPut<{ rule: Rule }>(`/rules/${id}`, changes).then(({ rule }) => rule);
export const deleteRule = (id: string) => apiDelete(`/rules/${id}`);
export const checkRule = (rule_content: string) => apiPost<RuleCheck>('/rules/validate', { rule_content });

export function tryRule(rule_content: string, sample: File | string): Promise<{ matches: RuleMatch[] }> {
  const form = new FormData();
  form.set('rule_content', rule_content);
  form.set(typeof sample === 'string' ? 'text' : 'file', sample);
  return apiUpload('/rules/test', form);
}

/** Bytes as text, with a dot for everything that is not a plain character. */
export const readable = (hex: string) =>
  (hex.match(/../g) ?? [])
    .map((pair) => parseInt(pair, 16))
    .map((code) => (code >= 32 && code < 127 ? String.fromCharCode(code) : '·'))
    .join('');
