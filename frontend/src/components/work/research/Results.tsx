'use client';

import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { ChartNoAxesColumn } from 'lucide-react';
import { datasetName, latestResults, modelName, percent, SUBJECTS, useResults, type Measured } from '@/lib/research';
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
      <div className="space-y-1 border-t border-line p-5 text-sm md:pr-[30%] md:pl-7">
        <p>{subject.note}</p>
        <p>
          <span className="font-medium text-ink">Found</span> is the share of threats a model recognized. <span className="font-medium text-ink">False alarms</span> is the share of harmless samples it
          called a threat. <span className="font-medium text-ink">Balance</span> (the F1 score) is high only when a model finds many threats and is rarely wrong.
        </p>
      </div>
    </>
  );
}

function Table({ rows }: { rows: Measured[] }) {
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Comparison of the models">
      <table className="w-full text-left tabular-nums">
        <thead className="border-b border-line text-sm text-mute">
          <tr>
            <th scope="col" className="py-3 pl-5 font-normal md:pl-7">Model</th>
            <th scope="col" className="px-1.5 text-right font-normal md:px-3">Found</th>
            <th scope="col" className="px-1.5 text-right font-normal md:px-3">False alarms</th>
            <th scope="col" className="pr-5 pl-1.5 font-normal max-md:text-right md:w-52 md:pr-7 md:pl-8">Balance</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rows.map((row, index) => (
            <tr key={`${row.dataset_id} ${row.model_name}`}>
              <th scope="row" className="py-3 pl-5 font-normal md:pl-7">
                <span className="block font-medium text-ink">{modelName(row.model_name)}</span>
                <span className="block text-sm text-mute">{datasetName(row.dataset_id)}</span>
              </th>
              <td className="px-1.5 text-right md:px-3">{percent(row.recall)}</td>
              <td className="px-1.5 text-right md:px-3">{percent(row.false_positive_rate)}</td>
              <td className="pr-5 pl-1.5 md:pr-7 md:pl-8">
                <span className="flex items-center justify-end gap-3">
                  <span aria-hidden className="h-1.5 flex-1 max-md:hidden overflow-hidden rounded-full bg-line">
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
