'use client';

import Link from 'next/link';
import { ArrowRight } from 'lucide-react';
import { datasetName, latestResults, modelName, percent, SUBJECTS, useResults, type Measured } from '@/lib/research';

export default function Overview() {
  const { data } = useResults();
  const results = latestResults(data ?? []);
  return (
    <>
      <p className="border-b border-line p-5 md:p-7 md:pr-[30%]">
        ThreatForge compares ways to find threats with machine learning. Every model is trained and tested on public or self-made data, and the results are kept here with their mistakes. The scanner uses its own models, so these numbers
        do not describe the accuracy of your scans.
      </p>
      <ul className="divide-y divide-line">
        {SUBJECTS.map(({ task, name, about }) => (
          <li key={task} className="grid items-center gap-x-10 gap-y-4 p-5 md:grid-cols-[minmax(0,1fr)_320px] md:p-7">
            <div>
              <h2 className="heading">{name}</h2>
              <p className="mt-1 max-w-[56ch]">{about}</p>
              <Link href={`/research/results?subject=${task}`} className="link mt-3">
                Compare the models
                <ArrowRight size={16} strokeWidth={1.75} />
              </Link>
            </div>
            <Best result={results.find((result) => result.task === task)} loading={!data} />
          </li>
        ))}
      </ul>
    </>
  );
}

function Best({ result, loading }: { result?: Measured; loading: boolean }) {
  if (!result) return <p className="text-mute">{loading ? '' : 'No results published yet'}</p>;
  return (
    <div>
      <p className="text-sm text-mute">Best model so far, on {datasetName(result.dataset_id)}</p>
      <p className="mt-1 flex items-baseline justify-between gap-4">
        <span className="font-medium text-ink">{modelName(result.model_name)}</span>
        <span className="text-[1.75rem] leading-9 font-medium tracking-tight text-ink tabular-nums">{percent(result.recall)}</span>
      </p>
      <p className="text-right text-sm">of the threats found, {percent(result.false_positive_rate)} false alarms</p>
    </div>
  );
}
