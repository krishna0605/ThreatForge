'use client';

import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { CircleHelp } from 'lucide-react';
import { datasetName, modelName, percent, useMistakes } from '@/lib/research';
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
  const { data: mistakes, isError, refetch } = useMistakes(kind.key);
  return (
    <>
      <div className="flex flex-wrap gap-1 border-b border-line px-3 py-3 md:px-5" role="group" aria-label="Kind of mistake">
        {KINDS.map(({ key, name }) => (
          <button key={key} type="button" aria-pressed={key === kind.key} onClick={() => router.replace(`${pathname}?kind=${key}`, { scroll: false })} className="choice">
            {name}
          </button>
        ))}
      </div>
      {isError && !mistakes ? (
        <LoadFailed what="The mistakes" retry={refetch} />
      ) : !mistakes ? (
        <RowsLoading rows={8} what="mistakes" />
      ) : mistakes.length ? (
        <>
          <p className="border-b border-line px-5 py-4 md:px-7">{kind.about}</p>
          <ul className="divide-y divide-line">
            {mistakes.slice(0, SHOWN).map((mistake) => (
              <li key={`${mistake.sample_id} ${mistake.model_name} ${mistake.dataset_id}`} className="flex items-center gap-4 px-5 py-3 md:px-7">
                <div className="min-w-0 flex-1">
                  <p className="font-medium text-ink [overflow-wrap:anywhere]">{mistake.sample_id}</p>
                  <p className="text-sm text-mute">
                    {modelName(mistake.model_name)} on {datasetName(mistake.dataset_id)}
                  </p>
                </div>
                {mistake.confidence !== null && <span className="shrink-0 text-sm tabular-nums">{percent(mistake.confidence)} sure</span>}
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
