'use client';

import { useState } from 'react';
import { Link2, LoaderCircle, X } from 'lucide-react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { CopyButton } from '@/components/result/FileFacts';
import { fullDate } from '@/lib/format';
import { createShareLink, getShareLinks, removeShareLink } from '@/lib/scans';
import Dialog from './Dialog';
import { reasonOf, say } from './Notice';

export default function ShareDialog({ scanId, onClose }: { scanId: string; onClose: () => void }) {
  const client = useQueryClient();
  const queryKey = ['share', scanId];
  const { data, isError } = useQuery({ queryKey, queryFn: () => getShareLinks(scanId), staleTime: 0 });
  const [busy, setBusy] = useState(false);

  const run = async (work: () => Promise<unknown>, failure: string) => {
    if (busy) return;
    setBusy(true);
    try {
      await work();
      await client.invalidateQueries({ queryKey });
    } catch (error) {
      say(reasonOf(error, failure), true);
    }
    setBusy(false);
  };

  return (
    <Dialog title="Share this report" onClose={onClose}>
      <p className="mt-2">
        Anyone with the link can read the report for 7 days, without an account. Your notes stay private.
      </p>
      {isError && <p className="mt-4 text-danger">The existing links did not load. Close this window and try again.</p>}
      <ul className="mt-5 space-y-3">
        {data?.links.map(({ id, share_url, expires_at }) => (
          <li key={id} className="rounded-xl border border-line p-3.5">
            <p className="truncate font-mono text-[0.8125rem] text-ink">{share_url}</p>
            <div className="mt-2 flex flex-wrap items-center gap-x-5 gap-y-1">
              <span className="mr-auto text-sm text-mute">Works until {fullDate(expires_at)}</span>
              <CopyButton text={share_url} label="Copy link" />
              <button
                type="button"
                onClick={() => run(() => removeShareLink(scanId, id), 'The link still works. Try again in a moment.')}
                className="link text-danger"
              >
                <X size={16} strokeWidth={1.75} />
                Turn off
              </button>
            </div>
          </li>
        ))}
      </ul>
      <button
        type="button"
        onClick={() => run(() => createShareLink(scanId), 'The link was not created. Try again in a moment.')}
        aria-disabled={busy}
        className={`btn btn-small mt-5 w-full ${data?.links.length ? 'btn-quiet' : 'btn-main'}`}
      >
        {busy ? <LoaderCircle size={18} strokeWidth={2} className="animate-spin" /> : <Link2 size={18} strokeWidth={1.75} />}
        {data?.links.length ? 'Create another link' : 'Create a link'}
      </button>
    </Dialog>
  );
}
