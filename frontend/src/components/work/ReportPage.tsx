'use client';

import Link from 'next/link';
import { useState } from 'react';
import { ArrowLeft, Braces, Download, FileX, Printer, ScanLine, Share2 } from 'lucide-react';
import ReportDocument from '@/components/result/ReportDocument';
import { ApiError } from '@/lib/api';
import { useScan } from '@/lib/scans';
import ShareDialog from './ShareDialog';
import { Blank, LoadFailed } from './States';
import { saveData, savePdf } from './save';

export default function ReportPage({ id }: { id: string }) {
  const { data: scan, error, refetch } = useScan(id);
  const [sharing, setSharing] = useState(false);
  const missing = error instanceof ApiError && error.status === 404;
  const finished = scan?.status === 'completed';

  return (
    <>
      <div className="mx-auto mb-5 flex max-w-[900px] flex-wrap items-center gap-2 print:hidden">
        <Link href="/reports" className="link mr-auto">
          <ArrowLeft size={16} strokeWidth={1.75} />
          Reports
        </Link>
        {finished && (
          <>
            <Link href={`/scans/${id}`} className="btn btn-quiet btn-small">
              <ScanLine size={18} strokeWidth={1.75} />
              Open scan
            </Link>
            <button type="button" onClick={() => setSharing(true)} className="btn btn-quiet btn-small">
              <Share2 size={18} strokeWidth={1.75} />
              Share
            </button>
            <button type="button" onClick={() => window.print()} className="btn btn-quiet btn-small max-sm:hidden">
              <Printer size={18} strokeWidth={1.75} />
              Print
            </button>
            <button type="button" onClick={() => saveData(scan)} className="btn btn-quiet btn-small max-sm:hidden">
              <Braces size={18} strokeWidth={1.75} />
              JSON
            </button>
            <button type="button" onClick={() => savePdf([scan])} className="btn btn-main btn-small">
              <Download size={18} strokeWidth={1.75} />
              Save as PDF
            </button>
          </>
        )}
      </div>
      {finished ? (
        <ReportDocument scan={scan} />
      ) : !scan && !error ? (
        <div role="status" aria-label="Loading the report" className="waiting mx-auto h-[70vh] max-w-[900px] rounded-2xl" />
      ) : (
        <section className="panel mx-auto max-w-[900px]">
          {scan ? (
            <Blank alone icon={ScanLine} title="There is no report yet" text="A report is ready as soon as its scan has finished.">
              <Link href={`/scans/${id}`} className="btn btn-quiet btn-small">
                Open scan
              </Link>
            </Blank>
          ) : missing ? (
            <Blank alone icon={FileX} title="This report does not exist" text="It may have been deleted, or it belongs to another account.">
              <Link href="/reports" className="btn btn-quiet btn-small">
                All reports
              </Link>
            </Blank>
          ) : (
            <LoadFailed what="This report" retry={refetch} />
          )}
        </section>
      )}
      {sharing && <ShareDialog scanId={id} onClose={() => setSharing(false)} />}
    </>
  );
}
