'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import type React from 'react';
import type {
  ResearchArtifactStatus,
  ResearchDataset,
  ResearchErrorRow,
  ResearchExperiment,
  ResearchExplanation,
  ResearchMetricRow,
  ResearchTopFeature,
} from '@/lib/api';

const tabs = [
  { href: '/research', label: 'Overview', icon: 'science' },
  { href: '/research/datasets', label: 'Datasets', icon: 'database' },
  { href: '/research/experiments', label: 'Experiments', icon: 'fact_check' },
  { href: '/research/results', label: 'Results', icon: 'monitoring' },
  { href: '/research/explainability', label: 'Explainability', icon: 'psychology' },
  { href: '/research/error-analysis', label: 'Errors', icon: 'rule_settings' },
];

export function ResearchPageHeader({
  title,
  subtitle,
  badge,
}: {
  title: string;
  subtitle: string;
  badge?: string;
}) {
  return (
    <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
      <div>
        <div className="flex items-center gap-2">
          <span className="material-symbols-outlined text-primary text-2xl" aria-hidden="true">science</span>
          {badge && <Badge>{badge}</Badge>}
        </div>
        <h1 className="mt-2 font-display text-2xl md:text-3xl font-bold text-text-main dark:text-white">
          {title}
        </h1>
        <p className="mt-1 max-w-4xl font-mono text-xs leading-6 text-text-muted dark:text-gray-400">
          {subtitle}
        </p>
      </div>
      <ResearchTabs />
    </div>
  );
}

export function ResearchTabs() {
  const pathname = usePathname();
  return (
    <nav className="flex max-w-full gap-2 overflow-x-auto pb-1" aria-label="Research sections">
      {tabs.map((tab) => {
        const active = pathname === tab.href || (tab.href !== '/research' && pathname.startsWith(`${tab.href}/`));
        return (
          <Link
            key={tab.href}
            href={tab.href}
            className={`flex items-center gap-1.5 whitespace-nowrap border px-3 py-2 no-underline font-mono text-[10px] uppercase tracking-wider transition-colors ${
              active
                ? 'border-primary/40 bg-primary/10 text-primary'
                : 'border-gray-200 text-text-muted hover:border-gray-400 hover:text-text-main dark:border-gray-700 dark:text-gray-400 dark:hover:text-white'
            }`}
          >
            <span className="material-symbols-outlined text-sm" aria-hidden="true">{tab.icon}</span>
            {tab.label}
          </Link>
        );
      })}
    </nav>
  );
}

export function ResearchStatusStrip({ status }: { status?: ResearchArtifactStatus }) {
  const items = [
    ['Datasets', status?.datasets_documented],
    ['Experiments', status?.experiments_indexed],
    ['Results', status?.results_available],
    ['Explanations', status?.explanations_available],
    ['Error Analysis', status?.error_analysis_available],
  ] as const;
  return (
    <div className="grid grid-cols-1 gap-3 md:grid-cols-5">
      {items.map(([label, enabled]) => (
        <div key={label} className="glass-panel border border-gray-200 p-4 dark:border-gray-800">
          <p className="font-mono text-[10px] uppercase tracking-wider text-text-muted dark:text-gray-500">{label}</p>
          <div className="mt-2 flex items-center gap-2">
            <span className={`h-2.5 w-2.5 rounded-full ${enabled ? 'bg-primary' : 'bg-yellow-500'}`} />
            <span className="font-mono text-xs font-bold text-text-main dark:text-white">
              {enabled ? 'AVAILABLE' : 'PENDING'}
            </span>
          </div>
        </div>
      ))}
    </div>
  );
}

export function MetricCard({ label, value, icon = 'analytics' }: { label: string; value: string | number; icon?: string }) {
  return (
    <div className="glass-panel border border-gray-200 p-4 dark:border-gray-800">
      <div className="flex items-center justify-between gap-3">
        <p className="font-mono text-[10px] uppercase tracking-wider text-text-muted dark:text-gray-500">{label}</p>
        <span className="material-symbols-outlined text-lg text-primary" aria-hidden="true">{icon}</span>
      </div>
      <p className="mt-3 font-display text-3xl font-bold text-text-main dark:text-white">{value}</p>
    </div>
  );
}

export function DatasetCard({ dataset }: { dataset: ResearchDataset }) {
  return (
    <article className="glass-panel border border-gray-200 p-5 dark:border-gray-800">
      <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
        <div>
          <h2 className="font-display text-lg font-bold text-text-main dark:text-white">{dataset.name}</h2>
          <p className="mt-1 font-mono text-xs text-text-muted dark:text-gray-400">{dataset.dataset_id}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Badge>{dataset.priority}</Badge>
          <Badge tone={dataset.status === 'deferred' ? 'warning' : 'neutral'}>{dataset.status}</Badge>
        </div>
      </div>
      <div className="mt-4 grid gap-3 md:grid-cols-2">
        <ResearchField label="Task" value={dataset.task} />
        <ResearchField label="Source" value={dataset.source_url ? <ExternalLink href={dataset.source_url}>Official source</ExternalLink> : 'Not listed'} />
        <ResearchField label="Raw path" value={sanitizePath(dataset.raw_path)} />
        <ResearchField label="Processed path" value={sanitizePath(dataset.processed_path)} />
        <ResearchField label="Safe on dev machine" value={dataset.safe_to_handle_on_dev_machine ? 'Yes' : 'No'} />
        <ResearchField label="Contains malware binaries" value={dataset.contains_malware_binaries ? 'Yes' : 'No'} />
      </div>
      {dataset.notes && (
        <p className="mt-4 border-t border-gray-200 pt-3 font-mono text-xs leading-5 text-text-muted dark:border-gray-800 dark:text-gray-400">
          {dataset.notes}
        </p>
      )}
    </article>
  );
}

export function ExperimentTable({ experiments }: { experiments: ResearchExperiment[] }) {
  if (!experiments.length) {
    return <ResearchEmptyState title="No indexed experiments" message="Run Phase 5-9 experiments and then run `flask index-research-artifacts` to populate this table." />;
  }
  return (
    <div className="overflow-x-auto border border-gray-200 dark:border-gray-800">
      <table className="w-full min-w-[920px] text-left">
        <thead className="bg-gray-50 dark:bg-gray-900">
          <tr className="font-mono text-[10px] uppercase tracking-wider text-text-muted dark:text-gray-500">
            <th className="px-4 py-3">Run</th>
            <th className="px-4 py-3">Dataset</th>
            <th className="px-4 py-3">Task</th>
            <th className="px-4 py-3">Stage</th>
            <th className="px-4 py-3">Seed</th>
            <th className="px-4 py-3">Status</th>
            <th className="px-4 py-3">Artifacts</th>
          </tr>
        </thead>
        <tbody>
          {experiments.map((experiment) => (
            <tr key={experiment.id || experiment.run_id} className="border-t border-gray-200 font-mono text-xs dark:border-gray-800">
              <td className="px-4 py-3 text-text-main dark:text-white">{experiment.run_id}</td>
              <td className="px-4 py-3">{experiment.dataset_id}</td>
              <td className="px-4 py-3">{experiment.task}</td>
              <td className="px-4 py-3">{experiment.model_stage || 'pending'}</td>
              <td className="px-4 py-3">{experiment.seed ?? '-'}</td>
              <td className="px-4 py-3"><Badge>{experiment.status}</Badge></td>
              <td className="px-4 py-3">
                <span className="text-text-muted dark:text-gray-400">
                  {artifactText(experiment)}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ResultsTable({ rows }: { rows: ResearchMetricRow[] }) {
  if (!rows.length) {
    return <ResearchEmptyState title="No metrics indexed" message="Metrics appear after real experiment runs are generated and indexed into the backend research tables." />;
  }
  return (
    <div className="overflow-x-auto border border-gray-200 dark:border-gray-800">
      <table className="w-full min-w-[980px] text-left">
        <thead className="bg-gray-50 dark:bg-gray-900">
          <tr className="font-mono text-[10px] uppercase tracking-wider text-text-muted dark:text-gray-500">
            {['Model', 'Run', 'Accuracy', 'Precision', 'Recall', 'F1', 'ROC-AUC', 'PR-AUC', 'FPR', 'FNR', 'Latency'].map((heading) => (
              <th key={heading} className="px-4 py-3">{heading}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={`${row.run_id}-${row.model_name}-${index}`} className="border-t border-gray-200 font-mono text-xs dark:border-gray-800">
              <td className="px-4 py-3 text-text-main dark:text-white">{row.model_name}</td>
              <td className="px-4 py-3">{row.run_id || '-'}</td>
              <td className="px-4 py-3">{formatMetric(row.accuracy)}</td>
              <td className="px-4 py-3">{formatMetric(row.precision)}</td>
              <td className="px-4 py-3">{formatMetric(row.recall)}</td>
              <td className="px-4 py-3">{formatMetric(row.f1)}</td>
              <td className="px-4 py-3">{formatMetric(row.roc_auc)}</td>
              <td className="px-4 py-3">{formatMetric(row.pr_auc)}</td>
              <td className="px-4 py-3">{formatMetric(row.false_positive_rate)}</td>
              <td className="px-4 py-3">{formatMetric(row.false_negative_rate)}</td>
              <td className="px-4 py-3">{row.latency_ms_per_sample == null ? '-' : `${Number(row.latency_ms_per_sample).toFixed(2)} ms`}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function FeatureImpactList({ features }: { features?: ResearchTopFeature[] }) {
  if (!features?.length) {
    return <p className="font-mono text-xs text-text-muted dark:text-gray-400">No feature impacts indexed yet.</p>;
  }
  return (
    <div className="space-y-2">
      {features.map((feature) => (
        <div key={`${feature.feature}-${String(feature.value)}`} className="border border-gray-200 p-3 dark:border-gray-800">
          <div className="flex items-center justify-between gap-3">
            <span className="font-mono text-xs font-bold text-text-main dark:text-white">{feature.feature}</span>
            <Badge tone={feature.direction === 'decreases_risk' ? 'success' : 'warning'}>{feature.direction || 'unknown'}</Badge>
          </div>
          <div className="mt-2 h-1.5 bg-gray-100 dark:bg-gray-800">
            <div
              className={`h-full ${feature.direction === 'decreases_risk' ? 'bg-green-500' : 'bg-yellow-500'}`}
              style={{ width: `${Math.min(Math.abs(Number(feature.impact || 0)) * 100, 100)}%` }}
            />
          </div>
          <p className="mt-2 font-mono text-[11px] text-text-muted dark:text-gray-400">
            value: {String(feature.value ?? '-')} · impact: {formatMetric(feature.impact)}
          </p>
        </div>
      ))}
    </div>
  );
}

export function ExplanationPanel({ explanation }: { explanation?: ResearchExplanation | null }) {
  if (!explanation) {
    return <ResearchEmptyState title="No explanation loaded" message="Enter an indexed sample ID to load Phase 7 explanation evidence." />;
  }
  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_1.2fr]">
      <section className="glass-panel border border-gray-200 p-5 dark:border-gray-800">
        <p className="font-mono text-[10px] uppercase tracking-wider text-text-muted dark:text-gray-500">Prediction</p>
        <h2 className="mt-2 font-display text-2xl font-bold text-text-main dark:text-white">{explanation.prediction_label || (explanation.prediction ?? 'Unknown')}</h2>
        <div className="mt-4 grid grid-cols-2 gap-3">
          <MetricMini label="Confidence" value={formatMetric(explanation.confidence)} />
          <MetricMini label="Risk" value={formatMetric(explanation.risk_score)} />
        </div>
        <p className="mt-4 font-mono text-xs leading-5 text-text-muted dark:text-gray-400">{explanation.analyst_explanation || 'No analyst summary indexed.'}</p>
        <p className="mt-4 border-t border-gray-200 pt-3 font-mono text-xs leading-5 text-text-main dark:border-gray-800 dark:text-white">
          {explanation.recommended_action || 'No recommended action indexed.'}
        </p>
      </section>
      <section className="glass-panel border border-gray-200 p-5 dark:border-gray-800">
        <h3 className="font-mono text-xs font-bold uppercase tracking-wider text-text-main dark:text-white">Top Features</h3>
        <div className="mt-4">
          <FeatureImpactList features={explanation.top_features} />
        </div>
        {explanation.limitations.length > 0 && (
          <div className="mt-4 border-t border-gray-200 pt-3 dark:border-gray-800">
            <p className="font-mono text-[10px] uppercase tracking-wider text-text-muted dark:text-gray-500">Limitations</p>
            <ul className="mt-2 space-y-1 font-mono text-xs text-text-muted dark:text-gray-400">
              {explanation.limitations.map((item) => <li key={item}>{item}</li>)}
            </ul>
          </div>
        )}
      </section>
    </div>
  );
}

export function ErrorAnalysisTable({ errors }: { errors: ResearchErrorRow[] }) {
  if (!errors.length) {
    return <ResearchEmptyState title="No indexed error rows" message="Run Phase 8 analysis and index artifacts before reviewing FP/FN cases here." />;
  }
  return (
    <div className="overflow-x-auto border border-gray-200 dark:border-gray-800">
      <table className="w-full min-w-[860px] text-left">
        <thead className="bg-gray-50 dark:bg-gray-900">
          <tr className="font-mono text-[10px] uppercase tracking-wider text-text-muted dark:text-gray-500">
            {['Sample', 'Type', 'True', 'Prediction', 'Confidence', 'Risk', 'Top Feature'].map((heading) => (
              <th key={heading} className="px-4 py-3">{heading}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {errors.map((row) => (
            <tr key={`${row.sample_id}-${row.error_type}`} className="border-t border-gray-200 font-mono text-xs dark:border-gray-800">
              <td className="px-4 py-3 text-text-main dark:text-white">{row.sample_id}</td>
              <td className="px-4 py-3"><Badge tone="warning">{row.error_type || 'case'}</Badge></td>
              <td className="px-4 py-3">{row.true_label ?? '-'}</td>
              <td className="px-4 py-3">{row.prediction_label || (row.prediction ?? '-')}</td>
              <td className="px-4 py-3">{formatMetric(row.confidence)}</td>
              <td className="px-4 py-3">{formatMetric(row.risk_score)}</td>
              <td className="px-4 py-3">{row.top_features?.[0]?.feature || '-'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ResearchEmptyState({ title, message }: { title: string; message: string }) {
  return (
    <div className="border border-dashed border-gray-300 p-8 text-center dark:border-gray-700">
      <span className="material-symbols-outlined text-3xl text-primary" aria-hidden="true">hourglass_empty</span>
      <h2 className="mt-3 font-display text-lg font-bold text-text-main dark:text-white">{title}</h2>
      <p className="mx-auto mt-2 max-w-2xl font-mono text-xs leading-5 text-text-muted dark:text-gray-400">{message}</p>
    </div>
  );
}

export function ResearchErrorState({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="border border-red-300 bg-red-50 p-5 dark:border-red-900/50 dark:bg-red-950/20">
      <p className="font-mono text-sm font-bold text-red-600 dark:text-red-300">Research data could not be loaded.</p>
      <p className="mt-1 font-mono text-xs text-red-500 dark:text-red-300">{message}</p>
      <button onClick={onRetry} className="mt-4 border border-red-300 px-3 py-2 font-mono text-xs text-red-600 hover:bg-red-100 dark:border-red-700 dark:text-red-300 dark:hover:bg-red-900/30">
        Retry
      </button>
    </div>
  );
}

export function ResearchSkeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-3">
      {Array.from({ length: rows }).map((_, index) => (
        <div key={index} className="h-20 animate-pulse bg-gray-100 dark:bg-gray-800/60" />
      ))}
    </div>
  );
}

export function Badge({ children, tone = 'neutral' }: { children: React.ReactNode; tone?: 'neutral' | 'warning' | 'success' }) {
  const color = tone === 'warning'
    ? 'border-yellow-500/30 bg-yellow-500/10 text-yellow-600 dark:text-yellow-300'
    : tone === 'success'
      ? 'border-green-500/30 bg-green-500/10 text-green-600 dark:text-green-300'
      : 'border-primary/30 bg-primary/10 text-primary';
  return <span className={`border px-2 py-1 font-mono text-[10px] uppercase tracking-wider ${color}`}>{children}</span>;
}

function ResearchField({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div>
      <p className="font-mono text-[10px] uppercase tracking-wider text-text-muted dark:text-gray-500">{label}</p>
      <div className="mt-1 break-words font-mono text-xs text-text-main dark:text-white">{value || '-'}</div>
    </div>
  );
}

function MetricMini({ label, value }: { label: string; value: string }) {
  return (
    <div className="border border-gray-200 p-3 dark:border-gray-800">
      <p className="font-mono text-[10px] uppercase tracking-wider text-text-muted dark:text-gray-500">{label}</p>
      <p className="mt-1 font-display text-xl font-bold text-text-main dark:text-white">{value}</p>
    </div>
  );
}

function ExternalLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <a href={href} target="_blank" rel="noreferrer" className="text-primary hover:underline">
      {children}
    </a>
  );
}

function sanitizePath(path?: string) {
  if (!path) return '-';
  if (/^[A-Za-z]:\\/.test(path) || path.startsWith('/')) return 'hidden';
  return path;
}

function artifactText(experiment: ResearchExperiment) {
  const availability = experiment.artifact_availability;
  if (!availability) return 'pending';
  return [
    availability.metrics ? 'metrics' : null,
    availability.analysis ? 'analysis' : null,
    availability.explanations ? 'explanations' : null,
  ].filter(Boolean).join(', ') || 'pending';
}

function formatMetric(value?: number | string | null) {
  if (value === null || value === undefined || value === '') return '-';
  if (typeof value === 'number') return value.toFixed(3);
  return String(value);
}
