'use client';

import { useState } from 'react';
import type React from 'react';
import { useQuery } from '@tanstack/react-query';
import { DatasetCard, ResearchErrorState, ResearchPageHeader, ResearchSkeleton } from '@/components/research';
import { getResearchDatasets } from '@/lib/api';
import { queryKeys } from '@/lib/queryKeys';

export default function ResearchDatasetsPage() {
  const [task, setTask] = useState('');
  const [priority, setPriority] = useState('');
  const [status, setStatus] = useState('');
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: queryKeys.researchDatasets(task, priority, status),
    queryFn: () => getResearchDatasets({ task, priority, status }),
    staleTime: 5 * 60_000,
  });

  return (
    <div className="space-y-6">
      <ResearchPageHeader
        title="Research Datasets"
        subtitle="Dataset governance, source, safety, and preprocessing status for the ThreatForge research tracks."
        badge="Manifest"
      />

      <FilterBar>
        <Select label="Task" value={task} onChange={setTask} options={['', 'network_anomaly_detection', 'malware_feature_classification', 'steganography_detection']} />
        <Select label="Priority" value={priority} onChange={setPriority} options={['', 'primary', 'secondary', 'deferred']} />
        <Select label="Status" value={status} onChange={setStatus} options={['', 'planned', 'source_verified', 'downloaded_local', 'deferred']} />
      </FilterBar>

      {isLoading && <ResearchSkeleton rows={4} />}
      {isError && <ResearchErrorState message={(error as Error).message} onRetry={() => void refetch()} />}
      {!isLoading && !isError && (
        <div className="grid gap-4 lg:grid-cols-2">
          {(data?.datasets || []).map((dataset) => <DatasetCard key={dataset.dataset_id} dataset={dataset} />)}
        </div>
      )}
    </div>
  );
}

function FilterBar({ children }: { children: React.ReactNode }) {
  return <div className="glass-panel border border-gray-200 p-4 dark:border-gray-800 grid gap-3 md:grid-cols-3">{children}</div>;
}

function Select({ label, value, onChange, options }: { label: string; value: string; onChange: (value: string) => void; options: string[] }) {
  return (
    <label className="flex flex-col gap-1">
      <span className="font-mono text-[10px] uppercase tracking-wider text-text-muted dark:text-gray-500">{label}</span>
      <select value={value} onChange={(event) => onChange(event.target.value)} className="border border-gray-300 bg-white px-3 py-2 font-mono text-xs text-text-main dark:border-gray-700 dark:bg-gray-900 dark:text-white">
        {options.map((option) => <option key={option || 'all'} value={option}>{option || 'all'}</option>)}
      </select>
    </label>
  );
}
