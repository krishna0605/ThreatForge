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

function Fact({ name, value, strong }: { name: string; value: string; strong?: boolean }) {
  return (
    <div>
      <dt className="text-[0.8125rem] text-mute md:sr-only">{name}</dt>
      <dd className={strong ? 'text-lg font-semibold tracking-[-0.02em] whitespace-nowrap text-ink tabular-nums' : 'tabular-nums'}>{value}</dd>
    </div>
  );
}
