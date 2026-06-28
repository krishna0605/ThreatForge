'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ResearchErrorState, ResearchPageHeader, ResearchSkeleton, ResultsTable } from '@/components/research';
import { getResearchResults } from '@/lib/api';
import { queryKeys } from '@/lib/queryKeys';

export default function ResearchResultsPage() {
  const [datasetId, setDatasetId] = useState('');
  const [task, setTask] = useState('');
  const [model, setModel] = useState('');
  const [stage, setStage] = useState('');
  const { data, isLoading, isFetching, isError, error, refetch } = useQuery({
    queryKey: queryKeys.researchResults(datasetId, task, model, stage),
    queryFn: () => getResearchResults({ dataset_id: datasetId, task, model, stage }),
    staleTime: 30_000,
  });

  return (
    <div className="space-y-6">
      <ResearchPageHeader
        title="Research Results"
        subtitle="Comparable model metrics for baseline and improved research runs after Phase 10 indexing."
        badge={isFetching ? 'Refreshing' : 'Metrics'}
      />

      <div className="glass-panel border border-gray-200 p-4 dark:border-gray-800 grid gap-3 md:grid-cols-4">
        <TextFilter label="Dataset" value={datasetId} onChange={setDatasetId} placeholder="cicids2017" />
        <TextFilter label="Task" value={task} onChange={setTask} placeholder="network..." />
        <TextFilter label="Model" value={model} onChange={setModel} placeholder="xgboost" />
        <TextFilter label="Stage" value={stage} onChange={setStage} placeholder="phase_6..." />
      </div>

      {isLoading && <ResearchSkeleton rows={4} />}
      {isError && <ResearchErrorState message={(error as Error).message} onRetry={() => void refetch()} />}
      {!isLoading && !isError && <ResultsTable rows={data?.metrics || []} />}

      {data?.limitations?.length ? (
        <section className="glass-panel border border-gray-200 p-5 dark:border-gray-800">
          <p className="font-mono text-[10px] uppercase tracking-wider text-text-muted dark:text-gray-500">Limitations</p>
          <ul className="mt-3 space-y-2 font-mono text-xs text-text-muted dark:text-gray-400">
            {data.limitations.map((item) => <li key={item}>{item}</li>)}
          </ul>
        </section>
      ) : null}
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
