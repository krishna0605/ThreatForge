'use client';

import Link from 'next/link';
import { useQuery } from '@tanstack/react-query';
import { getResearchOverview } from '@/lib/api';
import { queryKeys } from '@/lib/queryKeys';
import {
  MetricCard,
  ResearchEmptyState,
  ResearchErrorState,
  ResearchPageHeader,
  ResearchSkeleton,
  ResearchStatusStrip,
} from '@/components/research';

export default function ResearchOverviewPage() {
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: queryKeys.researchOverview,
    queryFn: getResearchOverview,
    staleTime: 60_000,
  });

  if (isLoading) {
    return <ResearchSkeleton rows={4} />;
  }

  if (isError) {
    return <ResearchErrorState message={(error as Error).message} onRetry={() => void refetch()} />;
  }

  return (
    <div className="space-y-6">
      <ResearchPageHeader
        title={data?.title || 'ThreatForge Research'}
        subtitle={data?.summary || 'Applied cybersecurity research pages for datasets, experiments, results, explanations, and error analysis.'}
        badge="Phase 12"
      />

      <ResearchStatusStrip status={data?.artifact_status} />

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <MetricCard label="Datasets" value={data?.counts.datasets ?? 0} icon="database" />
        <MetricCard label="Experiments" value={data?.counts.experiments ?? 0} icon="fact_check" />
        <MetricCard label="Models" value={data?.counts.models ?? 0} icon="memory" />
        <MetricCard label="Samples" value={data?.counts.sample_outputs ?? 0} icon="data_object" />
      </div>

      {!data?.artifact_status?.experiments_indexed && (
        <ResearchEmptyState
          title="Experiment artifacts are not indexed yet"
          message="The research interface is ready, but real runs need Phase 4 preprocessing, Phase 5-9 experiment generation, and Phase 10 artifact indexing before results appear here."
        />
      )}

      <section className="glass-panel border border-gray-200 p-5 dark:border-gray-800">
        <h2 className="font-display text-xl font-bold text-text-main dark:text-white">Research Questions</h2>
        <div className="mt-4 grid gap-3 md:grid-cols-2">
          {(data?.research_questions || []).map((question) => (
            <div key={question} className="border border-gray-200 p-4 dark:border-gray-800">
              <p className="font-mono text-xs leading-5 text-text-main dark:text-white">{question}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="grid gap-4 lg:grid-cols-3">
        {[
          ['Primary Track', 'network_anomaly_detection', 'Explainable network anomaly detection using public benchmark datasets.'],
          ['Secondary Track', 'malware_feature_classification', 'Safe feature-vector malware classification with rule evidence.'],
          ['Secondary Track', 'steganography_detection', 'Statistical and generated LSB steganography detection prototypes.'],
        ].map(([label, task, description]) => (
          <div key={task} className="glass-panel border border-gray-200 p-5 dark:border-gray-800">
            <p className="font-mono text-[10px] uppercase tracking-wider text-primary">{label}</p>
            <h3 className="mt-2 font-display text-lg font-bold text-text-main dark:text-white">{task}</h3>
            <p className="mt-2 font-mono text-xs leading-5 text-text-muted dark:text-gray-400">{description}</p>
          </div>
        ))}
      </section>

      <section className="glass-panel border border-gray-200 p-5 dark:border-gray-800">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <h2 className="font-display text-xl font-bold text-text-main dark:text-white">Latest Experiment</h2>
            <p className="mt-1 font-mono text-xs text-text-muted dark:text-gray-400">
              {data?.latest_experiment ? data.latest_experiment.run_id : 'No indexed run yet.'}
            </p>
          </div>
          <Link href="/research/experiments" className="border border-primary/30 px-3 py-2 font-mono text-xs text-primary no-underline hover:bg-primary/10">
            View Experiments
          </Link>
        </div>
      </section>
    </div>
  );
}
