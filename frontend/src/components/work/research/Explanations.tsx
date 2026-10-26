'use client';

import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { CircleHelp } from 'lucide-react';
import { ApiError } from '@/lib/api';
import { datasetName, modelName, percent, reasonName, useExplanation, useSamples, type Explanation, type Reason, type Sample } from '@/lib/research';
import { RowsLoading } from '../ScanRows';
import { Blank, LoadFailed } from '../States';

const keyOf = (sample: string, model: string | null) => `${model ?? ''} ${sample}`;
const MOST_REASONS = 8;
const ANSWERS: Record<string, string> = { benign: 'The model said: harmless', suspicious: 'The model said: suspicious', malicious: 'The model said: malicious' };

function groupByModel(samples: Sample[]) {
  const groups = new Map<string, Map<string, Sample>>();
  samples.forEach((sample) => {
    const name = `${modelName(sample.model_name)} on ${datasetName(sample.dataset_id)}`;
    if (!groups.has(name)) groups.set(name, new Map());
    groups.get(name)!.set(sample.sample_id, sample);
  });
  return [...groups].map(([name, found]) => ({ name, samples: [...found.values()] }));
}

/** Why a model decided the way it did, for one sample at a time. */
export default function Explanations() {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const { data: samples, isError, refetch } = useSamples();
  const sample = params.get('sample') ?? samples?.[0]?.sample_id ?? '';
  const model = params.get('sample') ? (params.get('model') ?? '') : (samples?.[0]?.model_name ?? '');
  const explanation = useExplanation(sample, model);

  if (isError && !samples) return <LoadFailed what="The explanations" retry={refetch} />;
  if (!samples) return <RowsLoading rows={6} what="explanations" />;
  if (!sample) return <Blank icon={CircleHelp} title="No explanations yet" text="They appear here once an experiment has been published." />;

  const open = (key: string) => {
    const chosen = samples.find((item) => keyOf(item.sample_id, item.model_name) === key);
    if (chosen) router.replace(`${pathname}?${new URLSearchParams({ sample: chosen.sample_id, model: chosen.model_name ?? '' })}`, { scroll: false });
  };
  const current = keyOf(sample, model);
  const listed = samples.some((item) => keyOf(item.sample_id, item.model_name) === current);
  return (
    <>
      <div className="border-b border-line p-5 md:px-7">
        <label className="flex flex-wrap items-center gap-3">
          <span className="font-medium text-ink">Sample</span>
          <select value={current} onChange={(event) => open(event.target.value)} className="control min-w-0 max-w-full">
            {!listed && <option value={current}>{sample}</option>}
            {groupByModel(samples).map((group) => (
              <optgroup key={group.name} label={group.name}>
                {group.samples.map((item) => (
                  <option key={item.sample_id} value={keyOf(item.sample_id, item.model_name)}>
                    {item.sample_id}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
        </label>
      </div>
      {explanation.data ? (
        <Reasons explanation={explanation.data} />
      ) : explanation.error instanceof ApiError && explanation.error.status === 404 ? (
        <Blank icon={CircleHelp} title="No explanation for this sample" text="Choose another one from the list." />
      ) : explanation.isError ? (
        <LoadFailed what="The explanation" retry={explanation.refetch} />
      ) : (
        <RowsLoading rows={4} what="the explanation" />
      )}
    </>
  );
}

const shown = (value: unknown) => (typeof value === 'number' ? value.toLocaleString(undefined, { maximumFractionDigits: 3 }) : String(value ?? ''));

function Reasons({ explanation }: { explanation: Explanation }) {
  const reasons = explanation.top_features.filter((reason) => typeof reason === 'object' && reason?.feature).slice(0, MOST_REASONS);
  const largest = Math.max(...reasons.map(({ impact }) => Math.abs(impact ?? 0)), 0);
  return (
    <div className="p-5 md:p-7">
      <h2 className="heading">{explanation.prediction_label ? `The model said: ${explanation.prediction_label.toLowerCase()}` : 'What the model saw'}</h2>
      <p className="mt-1">
        {modelName(explanation.model)} on {datasetName(explanation.dataset_id)}
        {explanation.confidence !== null && `, threat score ${percent(explanation.confidence)}`}
      </p>
      {explanation.analyst_explanation && <p className="mt-4 max-w-[72ch]">{explanation.analyst_explanation}</p>}
      {reasons.length > 0 && (
        <>
          <h3 className="mt-7 mb-3 font-medium">What counted most</h3>
          <ul className="max-w-3xl space-y-3">
            {reasons.map((reason) => (
              <ReasonRow key={reason.feature} reason={reason} share={largest ? Math.abs(reason.impact ?? 0) / largest : 0} />
            ))}
          </ul>
        </>
      )}
      <p className="mt-7 max-w-[72ch] text-sm text-mute">The list shows what moved the answer of the model. It does not prove that something is dangerous or harmless.</p>
    </div>
  );
}

function ReasonRow({ reason, share }: { reason: Reason; share: number }) {
  const lowers = !!reason.direction?.includes('decrease');
  return (
    <li className="grid gap-x-6 gap-y-1 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] sm:items-center">
      <span className="min-w-0">
        <span className="text-ink [overflow-wrap:anywhere]">{words(reason.feature)}</span>
        <span className="text-mute tabular-nums"> {shown(reason.value)}</span>
      </span>
      <span className="flex items-center gap-3">
        <span aria-hidden className="h-1.5 flex-1 overflow-hidden rounded-full bg-line">
          <span className={`block h-full rounded-full ${lowers ? 'bg-mute' : 'bg-accent'}`} style={{ width: `${share * 100}%` }} />
        </span>
        <span className="w-28 text-sm">{lowers ? 'Less suspicious' : 'More suspicious'}</span>
      </span>
    </li>
  );
}
