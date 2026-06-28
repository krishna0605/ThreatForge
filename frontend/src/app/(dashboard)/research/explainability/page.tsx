'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ExplanationPanel, ResearchErrorState, ResearchPageHeader } from '@/components/research';
import { getResearchExplainability } from '@/lib/api';
import { queryKeys } from '@/lib/queryKeys';

export default function ResearchExplainabilityPage() {
  const [sampleInput, setSampleInput] = useState('');
  const [sampleId, setSampleId] = useState('');
  const [runId, setRunId] = useState('');
  const [model, setModel] = useState('');
  const enabled = sampleId.trim().length > 0;
  const { data, isFetching, isError, error, refetch } = useQuery({
    queryKey: queryKeys.researchExplainability(sampleId, runId, model),
    queryFn: () => getResearchExplainability(sampleId, { run_id: runId, model }),
    enabled,
    staleTime: 60_000,
    retry: false,
  });

  const load = () => setSampleId(sampleInput.trim());

  return (
    <div className="space-y-6">
      <ResearchPageHeader
        title="Research Explainability"
        subtitle="Sample-level model evidence, top features, rule matches, analyst summaries, recommended actions, and limitations."
        badge={isFetching ? 'Loading' : 'Phase 7'}
      />

      <div className="glass-panel border border-gray-200 p-4 dark:border-gray-800 grid gap-3 md:grid-cols-[1fr_1fr_1fr_auto]">
        <TextInput label="Sample ID" value={sampleInput} onChange={setSampleInput} placeholder="test-000001" />
        <TextInput label="Run ID" value={runId} onChange={setRunId} placeholder="optional" />
        <TextInput label="Model" value={model} onChange={setModel} placeholder="optional" />
        <button
          onClick={load}
          disabled={!sampleInput.trim()}
          className="self-end border border-primary/40 px-4 py-2 font-mono text-xs text-primary disabled:opacity-40 hover:bg-primary/10"
        >
          Load
        </button>
      </div>

      {!enabled && (
        <ExplanationPanel explanation={null} />
      )}
      {isError && <ResearchErrorState message={(error as Error).message} onRetry={() => void refetch()} />}
      {enabled && !isError && <ExplanationPanel explanation={data || null} />}
    </div>
  );
}

function TextInput({ label, value, onChange, placeholder }: { label: string; value: string; onChange: (value: string) => void; placeholder: string }) {
  return (
    <label className="flex flex-col gap-1">
      <span className="font-mono text-[10px] uppercase tracking-wider text-text-muted dark:text-gray-500">{label}</span>
      <input value={value} onChange={(event) => onChange(event.target.value)} placeholder={placeholder} className="border border-gray-300 bg-white px-3 py-2 font-mono text-xs text-text-main placeholder:text-gray-400 dark:border-gray-700 dark:bg-gray-900 dark:text-white" />
    </label>
  );
}
