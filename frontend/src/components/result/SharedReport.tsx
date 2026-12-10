'use client';

import Link from 'next/link';
import { useCallback, useEffect, useState } from 'react';
import { Download, LoaderCircle, Printer } from 'lucide-react';
import { apiUrl } from '@/lib/address';
import { fullDate } from '@/lib/format';
import type { ScanDetail } from '@/lib/scans';
import ReportDocument from './ReportDocument';

/** A report that someone shared. It needs no account and shows no private notes. */
export default function SharedReport({ token }: { token: string }) {
  const [scan, setScan] = useState<ScanDetail | null>(null);
  const [problem, setProblem] = useState<'gone' | 'offline' | null>(null);
  const [note, setNote] = useState('');

  const load = useCallback(async () => {
    try {
      const response = await fetch(apiUrl(`/shared/${encodeURIComponent(token)}`));
      if (response.ok) setScan(await response.json());
      else setProblem(response.status === 404 || response.status === 410 ? 'gone' : 'offline');
    } catch {
      setProblem('offline');
    }
  }, [token]);
  useEffect(() => {
    // Nothing is set before the answer arrives.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
  }, [load]);

  const savePdf = async () => {
    try {
      const { saveReportPdf } = await import('@/lib/reportPdf');
      await saveReportPdf([scan!]);
      setNote('');
    } catch {
      setNote('The PDF was not created. Try again in a moment.');
    }
  };

  if (!scan) {
    return (
      <section className="wrap flex min-h-[70svh] flex-col items-center justify-center py-16 text-center">
        {problem ? (
          <>
            <h1 className="title">
              {problem === 'gone' ? <>This link no longer <em>works</em></> : <>The report did not <em>load</em></>}
            </h1>
            <p className="lead mt-4 max-w-[48ch]">
              {problem === 'gone'
                ? 'It has expired or was turned off. Ask the person who sent it for a new one.'
                : 'The server did not answer. It may be starting, which can take up to a minute.'}
            </p>
            {problem === 'gone' ? (
              <Link href="/" className="btn btn-main mt-8">
                About ThreatForge
              </Link>
            ) : (
              <button type="button" onClick={() => { setProblem(null); load(); }} className="btn btn-main mt-8">
                Try again
              </button>
            )}
          </>
        ) : (
          <p role="status" className="flex items-center gap-3">
            <LoaderCircle size={20} strokeWidth={1.75} className="animate-spin text-accent" />
            Opening the report
          </p>
        )}
      </section>
    );
  }

  return (
    <div className="wrap py-10 print:p-0">
      <div className="mx-auto mb-5 flex max-w-[900px] flex-wrap items-center gap-2 print:hidden">
        <p className="mr-auto">Shared with you until {fullDate(scan.expires_at!)}</p>
        <button type="button" onClick={() => window.print()} className="btn btn-quiet btn-small max-sm:hidden">
          <Printer size={18} strokeWidth={1.75} />
          Print
        </button>
        <button type="button" onClick={savePdf} className="btn btn-main btn-small">
          <Download size={18} strokeWidth={1.75} />
          Save as PDF
        </button>
        <p role="status" className="w-full text-right text-danger empty:hidden">
          {note}
        </p>
      </div>
      <ReportDocument scan={scan} />
    </div>
  );
}
