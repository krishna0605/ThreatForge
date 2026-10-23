'use client';

import Link from 'next/link';
import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { ChevronRight, CircleHelp } from 'lucide-react';
import { datasetName, modelName, percent, useSamples } from '@/lib/research';
import { RowsLoading } from '../ScanRows';
import { Blank, LoadFailed } from '../States';

const KINDS = [
  { key: 'false_negative', name: 'Missed threats', about: 'The model called these harmless, but they were attacks or malware.' },
  { key: 'false_positive', name: 'False alarms', about: 'The model warned about these, but they were harmless.' },
  { key: 'high_confidence_error', name: 'Sure and wrong', about: 'The model was very certain about these answers, and they were wrong.' },
];
const SHOWN = 40;

export default function Mistakes() {
  const router = useRouter();
  const pathname = usePathname();
  const wanted = useSearchParams().get('kind');
  const kind = KINDS.find(({ key }) => key === wanted) ?? KINDS[0];
  const { data: samples, isError, refetch } = useSamples(kind.key);
  return (
    <>
      <div className="flex flex-wrap gap-1 border-b border-line px-3 py-3 md:px-5" role="group" aria-label="Kind of mistake">
        {KINDS.map(({ key, name }) => (
          <button key={key} type="button" aria-pressed={key === kind.key} onClick={() => router.replace(`${pathname}?kind=${key}`, { scroll: false })} className="choice">
            {name}
          </button>
        ))}
      </div>
      {isError && !samples ? (
        <LoadFailed what="The mistakes" retry={refetch} />
      ) : !samples ? (
        <RowsLoading rows={8} what="mistakes" />
      ) : samples.length ? (
        <>
          <p className="border-b border-line px-5 py-4 md:px-7">{kind.about}</p>
          <ul className="divide-y divide-line">
            {samples.slice(0, SHOWN).map((sample, index) => (
              <li key={`${sample.sample_id} ${sample.model_name} ${index}`} className="relative flex items-center gap-4 px-5 py-3 hover:bg-soft md:px-7">
                <div className="min-w-0 flex-1">
                  <Link
                    href={`/research/explainability?${new URLSearchParams({ sample: sample.sample_id, model: sample.model_name ?? '' })}`}
                    className="font-medium text-ink [overflow-wrap:anywhere] after:absolute after:inset-0"
                  >
                    {sample.sample_id}
                  </Link>
                  <p className="text-sm text-mute">
                    {modelName(sample.model_name)} on {datasetName(sample.dataset_id)}
                  </p>
                </div>
                {sample.confidence !== null && <span className="shrink-0 text-sm tabular-nums">{percent(sample.confidence)} sure</span>}
                <ChevronRight size={18} strokeWidth={1.75} className="shrink-0 text-mute" />
              </li>
            ))}
          </ul>
        </>
      ) : (
        <Blank icon={CircleHelp} title="Nothing here yet" text="Mistakes of this kind appear once an experiment with them has been published." />
      )}
    </>
  );
}
