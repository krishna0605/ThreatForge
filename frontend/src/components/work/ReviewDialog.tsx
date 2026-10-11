'use client';

import { useState } from 'react';
import { reviewScan, type ScanDetail } from '@/lib/scans';
import Dialog from './Dialog';
import { reasonOf, say } from './Notice';

export function ReviewDialog({ scan, onClose, onSaved }: { scan: ScanDetail; onClose: () => void; onSaved: () => void }) {
  const [busy, setBusy] = useState(false);
  const save = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    try {
      await reviewScan(scan.id, true, String(new FormData(event.currentTarget).get('note')));
      onSaved();
      onClose();
    } catch (error) {
      say(reasonOf(error, 'The review was not saved. Try again in a moment.'), true);
      setBusy(false);
    }
  };
  return (
    <Dialog title={scan.reviewed_at ? 'Edit your note' : 'Mark as reviewed'} onClose={onClose}>
      <form onSubmit={save} className="mt-4">
        <label htmlFor="review-note" className="font-medium text-ink">
          Note <span className="font-normal text-mute">(optional, only you can see it)</span>
        </label>
        <textarea
          id="review-note"
          name="note"
          rows={4}
          maxLength={1000}
          defaultValue={scan.review_note ?? ''}
          placeholder="What did you find out?"
          className="control mt-2 h-auto w-full py-2.5"
        />
        <div className="mt-5 flex justify-end gap-3">
          <button type="button" onClick={onClose} className="btn btn-quiet btn-small">
            Cancel
          </button>
          <button type="submit" aria-disabled={busy} className="btn btn-main btn-small">
            {scan.reviewed_at ? 'Save note' : 'Mark as reviewed'}
          </button>
        </div>
      </form>
    </Dialog>
  );
}
