'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ErrorAnalysisTable, MetricCard, ResearchErrorState, ResearchPageHeader, ResearchSkeleton } from '@/components/research';
import { getResearchErrorAnalysis } from '@/lib/api';
import { queryKeys } from '@/lib/queryKeys';

export default function ResearchErrorAnalysisPage() {
  const [runId, setRunId] = useState('');
  const [model, setModel] = useState('');
  const [errorType, setErrorType] = useState('');
  const [limit, setLimit] = useState(25);
  const { data, isLoading, isFetching, isError, error, refetch } = useQuery({
    queryKey: queryKeys.researchErrorAnalysis(runId, model, errorType, limit),
    queryFn: () => getResearchErrorAnalysis({ run_id: runId, model, error_type: errorType, limit }),
    staleTime: 30_000,
  });

  return (
    <div className="space-y-6">
      <ResearchPageHeader
        title="Research Error Analysis"
        subtitle="False positives, false negatives, high-confidence errors, case studies, and threshold-tradeoff evidence."
        badge={isFetching ? 'Refreshing' : 'Phase 8'}
      />

      <div className="glass-panel border border-gray-200 p-4 dark:border-gray-800 grid gap-3 md:grid-cols-4">
        <TextFilter label="Run ID" value={runId} onChange={setRunId} placeholder="optional" />
        <TextFilter label="Model" value={model} onChange={setModel} placeholder="optional" />
        <label className="flex flex-col gap-1">
          <span className="font-mono text-[10px] uppercase tracking-wider text-text-muted dark:text-gray-500">Error Type</span>
          <select value={errorType} onChange={(event) => setErrorType(event.target.value)} className="border border-gray-300 bg-white px-3 py-2 font-mono text-xs text-text-main dark:border-gray-700 dark:bg-gray-900 dark:text-white">
            {['', 'false_positive', 'false_negative', 'high_confidence_error', 'case_study'].map((value) => (
              <option key={value || 'all'} value={value}>{value || 'all'}</option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span className="font-mono text-[10px] uppercase tracking-wider text-text-muted dark:text-gray-500">Limit</span>
          <input type="number" min={1} max={100} value={limit} onChange={(event) => setLimit(Number(event.target.value) || 25)} className="border border-gray-300 bg-white px-3 py-2 font-mono text-xs text-text-main dark:border-gray-700 dark:bg-gray-900 dark:text-white" />
        </label>
      </div>

      {isLoading && <ResearchSkeleton rows={4} />}
      {isError && <ResearchErrorState message={(error as Error).message} onRetry={() => void refetch()} />}
      {!isLoading && !isError && (
        <>
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <MetricCard label="False Positives" value={data?.summary.false_positive_count ?? 0} icon="report" />
            <MetricCard label="False Negatives" value={data?.summary.false_negative_count ?? 0} icon="warning" />
            <MetricCard label="High Confidence" value={data?.summary.high_confidence_error_count ?? 0} icon="priority_high" />
            <MetricCard label="Case Studies" value={data?.summary.case_study_count ?? 0} icon="article" />
          </div>
          <ErrorAnalysisTable errors={data?.errors || []} />
          {data?.limitations?.length ? (
            <section className="glass-panel border border-gray-200 p-5 dark:border-gray-800">
              <p className="font-mono text-[10px] uppercase tracking-wider text-text-muted dark:text-gray-500">Limitations</p>
              <ul className="mt-3 space-y-2 font-mono text-xs text-text-muted dark:text-gray-400">
                {data.limitations.map((item) => <li key={item}>{item}</li>)}
              </ul>
            </section>
          ) : null}
        </>
      )}
    </div>
  );
}

function TextFilter({ label, value, onChange, placeholder }: { label: string; value: string; onChange: (value: string) => void; placeholder: string }) {
  return (
    <label className="flex flex-col gap-1">
      <span className="font-mono text-[10px] uppercase tracking-wider text-text-muted dark:text-gray-500">{label}</span>
      <input value={value} onChange={(event) => onChange(event.target.value)} placeholder={placeholder} className="border border-gray-300 bg-white px-3 py-2 font-mono text-xs text-text-main placeholder:text-gray-400 dark:border-gray-700 dark:bg-gray-900 dark:text-white" />
    </label>
  );
}
