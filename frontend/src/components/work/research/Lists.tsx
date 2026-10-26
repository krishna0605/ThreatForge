'use client';

import { ArrowUpRight, FlaskConical } from 'lucide-react';
import { fullDate, plural } from '@/lib/format';
import { datasetAbout, datasetName, modelName, percent, startOf, subjectName, useDatasets, useResults, useRuns, type Measured } from '@/lib/research';
import { RowsLoading } from '../ScanRows';
import { Blank, LoadFailed } from '../States';

export function Datasets() {
  const { data: datasets, isError, refetch } = useDatasets();
  if (isError && !datasets) return <LoadFailed what="The datasets" retry={refetch} />;
  if (!datasets) return <RowsLoading rows={6} what="datasets" />;
  return (
    <ul className="divide-y divide-line">
      {datasets.map((dataset) => (
        <li key={dataset.dataset_id} className="grid gap-x-8 gap-y-1 p-5 md:grid-cols-[220px_minmax(0,1fr)_auto] md:px-7">
          <div>
            <h2 className="font-medium">{datasetName(dataset.dataset_id)}</h2>
            <p className="text-sm text-mute">{subjectName(dataset.task)}</p>
          </div>
          <p className="max-w-[68ch]">{datasetAbout(dataset)}</p>
          {dataset.source_url?.startsWith('https://') && (
            <a href={dataset.source_url} target="_blank" rel="noreferrer" aria-label={`Website of ${dataset.name}`} className="link self-start">
              Website
              <ArrowUpRight size={16} strokeWidth={1.75} />
            </a>
          )}
        </li>
      ))}
    </ul>
  );
}

export function Experiments() {
  const { data: runs, isError, refetch } = useRuns();
  const { data: results } = useResults();
  if (isError && !runs) return <LoadFailed what="The experiments" retry={refetch} />;
  if (!runs) return <RowsLoading rows={8} what="experiments" />;
  if (!runs.length) return <Blank icon={FlaskConical} title="No experiments yet" text="They appear here once their results have been published." />;
  return (
    <ul className="divide-y divide-line">
      {runs.toSorted((a, b) => startOf(b.run_id).localeCompare(startOf(a.run_id))).map((run) => {
        const models = (results ?? []).filter(({ run_id }) => run_id === run.run_id).toSorted((a, b) => (b.f1 ?? -1) - (a.f1 ?? -1));
        return (
          <li key={run.id}>
            <details className="group">
              <summary className="grid list-none gap-x-6 gap-y-1 px-5 py-4 hover:bg-soft md:grid-cols-[minmax(0,1fr)_auto] md:px-7 [&::-webkit-details-marker]:hidden">
                <span>
                  <span className="block font-medium text-ink group-open:text-accent">{models.length ? titleOf(models) : subjectName(run.task)}</span>
                  <span className="block text-sm text-mute">
                    {subjectName(run.task)} on {datasetName(run.dataset_id)}
                  </span>
                </span>
                <span className="text-mute max-md:text-sm">{fullDate(startOf(run.run_id) || run.created_at)}</span>
              </summary>
              <div className="space-y-3 px-5 pb-5 md:px-7">
                <ul className="max-w-xl">
                  {models.map((model) => (
                    <li key={model.model_name} className="flex justify-between gap-6 border-b border-line py-2 last:border-b-0">
                      <span className="text-ink">{modelName(model.model_name)}</span>
                      <span className="tabular-nums">
                        {percent(model.recall)} found, {percent(model.false_positive_rate)} false alarms
                      </span>
                    </li>
                  ))}
                </ul>
                <p className="font-mono text-sm text-mute [overflow-wrap:anywhere]">
                  {run.run_id}
                  {run.seed !== null && `, seed ${run.seed}`}
                </p>
              </div>
            </details>
          </li>
        );
      })}
    </ul>
  );
}

const titleOf = (models: Measured[], improved: boolean) =>
  !models.length ? (improved ? 'Improved model' : 'Simple methods') : models.length === 1 ? modelName(models[0].model_name) : `${plural(models.length, 'method')} compared`;

/** The name of a run ends with the moment it started, for example 20260608T165149227451Z. */
export function startOf(run: string) {
  const [, year, month, day, hour, minute] = run.match(/_(\d{4})(\d\d)(\d\d)T(\d\d)(\d\d)\d*Z$/) ?? [];
  return year ? `${year}-${month}-${day}T${hour}:${minute}:00Z` : null;
}
