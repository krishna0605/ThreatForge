'use client';

import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { ChartNoAxesColumn } from 'lucide-react';
import { datasetName, isImproved, latestResults, modelName, percent, SUBJECTS, useResults, type Measured } from '@/lib/research';
import { RowsLoading } from '../ScanRows';
import { Blank, LoadFailed } from '../States';

export default function Results() {
  const { data, isError, refetch } = useResults();
  const wanted = useSearchParams().get('subject');
  const subject = SUBJECTS.find(({ task }) => task === wanted) ?? SUBJECTS[0];

  if (isError && !data) return <LoadFailed what="The results" retry={refetch} />;
  if (!data) return <RowsLoading rows={8} what="results" />;
  if (!data.length) return <Blank icon={ChartNoAxesColumn} title="No results yet" text="They appear here once an experiment has been published." />;
  const rows = latestResults(data).filter(({ task }) => task === subject.task);

  return (
    <>
      <nav aria-label="Subject" className="flex flex-wrap gap-1 border-b border-line px-3 py-3 md:px-5">
        {SUBJECTS.map(({ task, name }) => (
          <Link key={task} href={`/research/results?subject=${task}`} aria-current={task === subject.task ? 'true' : undefined} className="choice">
            {name}
          </Link>
        ))}
      </nav>
      {rows.length ? <Table rows={rows} /> : <p className="p-7 text-center">No results for this subject yet.</p>}
      <div className="max-w-[76ch] space-y-1 border-t border-line p-5 text-sm md:px-7">
        <p>
          <span className="font-medium text-ink">Found</span> is the share of threats a model recognized. <span className="font-medium text-ink">False alarms</span> is the share of harmless samples it
          called a threat. <span className="font-medium text-ink">Balance</span> (the F1 score) is high only when a model finds many threats and is rarely wrong.
        </p>
        {subject.task === 'steganography_detection' && (
          <p>Several methods reach 100% because we made these pictures ourselves in one simple way. Real pictures are much harder.</p>
        )}
        {subject.task === 'network_anomaly_detection' && <p>Training and test data come from the same recording, so expect lower numbers on another network.</p>}
      </div>
    </>
  );
}

function Table({ rows }: { rows: Measured[] }) {
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Comparison of the models">
      <table className="w-full min-w-[620px] text-left tabular-nums">
        <thead className="border-b border-line text-sm text-mute">
          <tr>
            <th scope="col" className="py-3 pl-5 font-normal md:pl-7">Model</th>
            <th scope="col" className="px-3 text-right font-normal">Found</th>
            <th scope="col" className="px-3 text-right font-normal">False alarms</th>
            <th scope="col" className="w-52 pr-5 pl-8 font-normal md:pr-7">Balance</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rows.map((row, index) => (
            <tr key={`${row.dataset_id} ${row.model_name}`}>
              <th scope="row" className="py-3 pl-5 font-normal md:pl-7">
                <span className="block font-medium text-ink">{modelName(row.model_name)}</span>
                <span className="block text-sm text-mute">
                  {datasetName(row.dataset_id)}
                  {!isImproved(row.model_stage) && ' · Simple method to compare with'}
                </span>
              </th>
              <td className="px-3 text-right">{percent(row.recall)}</td>
              <td className="px-3 text-right">{percent(row.false_positive_rate)}</td>
              <td className="pr-5 pl-8 md:pr-7">
                <span className="flex items-center gap-3">
                  <span aria-hidden className="h-1.5 flex-1 overflow-hidden rounded-full bg-line">
                    <span className={`block h-full rounded-full ${index ? 'bg-mute' : 'bg-accent'}`} style={{ width: `${(row.f1 ?? 0) * 100}%` }} />
                  </span>
                  <span className="w-12 text-right text-ink">{percent(row.f1)}</span>
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
