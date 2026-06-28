'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ExperimentTable, ResearchErrorState, ResearchPageHeader, ResearchSkeleton } from '@/components/research';
import { getResearchExperiments } from '@/lib/api';
import { queryKeys } from '@/lib/queryKeys';

export default function ResearchExperimentsPage() {
  const [page, setPage] = useState(1);
  const [datasetId, setDatasetId] = useState('');
  const [task, setTask] = useState('');
  const [model, setModel] = useState('');
  const [stage, setStage] = useState('');
  const [status, setStatus] = useState('');
  const { data, isLoading, isFetching, isError, error, refetch } = useQuery({
    queryKey: queryKeys.researchExperiments(page, datasetId, task, model, stage, status),
    queryFn: () => getResearchExperiments({ page, per_page: 20, dataset_id: datasetId, task, model, stage, status }),
    staleTime: 30_000,
  });

  const pages = data?.pagination.pages || 0;

  return (
    <div className="space-y-6">
      <ResearchPageHeader
        title="Research Experiments"
        subtitle="Indexed experiment runs, configs, metrics availability, explanation availability, and analysis state."
        badge={isFetching ? 'Refreshing' : 'Indexed Runs'}
      />

      <div className="glass-panel border border-gray-200 p-4 dark:border-gray-800 grid gap-3 md:grid-cols-5">
        <TextFilter label="Dataset" value={datasetId} onChange={(value) => { setDatasetId(value); setPage(1); }} placeholder="cicids2017" />
        <TextFilter label="Task" value={task} onChange={(value) => { setTask(value); setPage(1); }} placeholder="network..." />
        <TextFilter label="Model" value={model} onChange={(value) => { setModel(value); setPage(1); }} placeholder="xgboost" />
        <TextFilter label="Stage" value={stage} onChange={(value) => { setStage(value); setPage(1); }} placeholder="phase_6..." />
        <TextFilter label="Status" value={status} onChange={(value) => { setStatus(value); setPage(1); }} placeholder="indexed" />
      </div>

      {isLoading && <ResearchSkeleton rows={4} />}
      {isError && <ResearchErrorState message={(error as Error).message} onRetry={() => void refetch()} />}
      {!isLoading && !isError && <ExperimentTable experiments={data?.experiments || []} />}

      <div className="flex items-center justify-between">
        <p className="font-mono text-xs text-text-muted dark:text-gray-500">
          Page {data?.pagination.page || page} of {pages || 1} · {data?.pagination.total || 0} runs
        </p>
        <div className="flex gap-2">
          <button disabled={page <= 1} onClick={() => setPage((value) => Math.max(1, value - 1))} className="border border-gray-300 px-3 py-2 font-mono text-xs disabled:opacity-40 dark:border-gray-700">
            Previous
          </button>
          <button disabled={pages === 0 || page >= pages} onClick={() => setPage((value) => value + 1)} className="border border-gray-300 px-3 py-2 font-mono text-xs disabled:opacity-40 dark:border-gray-700">
            Next
          </button>
        </div>
      </div>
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
