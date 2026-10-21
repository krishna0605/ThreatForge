'use client';

import { useEffect, useId, useRef } from 'react';
import { X } from 'lucide-react';

/** Opens as soon as it is shown. Escape, the cross and a click beside it all call `onClose`. */
export default function Dialog({ title, onClose, children }: { title: string; onClose: () => void; children: React.ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => ref.current?.showModal(), []);
  return (
    <dialog
      ref={ref}
      aria-labelledby={id}
      onClose={onClose}
      onClick={(event) => event.target === event.currentTarget && ref.current?.close()}
      className="panel appear w-[min(520px,calc(100vw-32px))]"
    >
      <div className="p-6">
        <div className="flex items-start justify-between gap-4">
          <h2 id={id} className="heading">
            {title}
          </h2>
          <button type="button" onClick={() => ref.current?.close()} aria-label="Close" className="tool -mt-1.5 -mr-2">
            <X size={18} strokeWidth={1.75} />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}

export function DeleteDialog({ count, name, busy, onDelete, onClose }: {
  count: number;
  name?: string;
  busy: boolean;
  onDelete: () => void;
  onClose: () => void;
}) {
  const what = count === 1 ? 'this scan' : `${count} scans`;
  return (
    <ConfirmDialog title={`Delete ${what}?`} action={`Delete ${what}`} busy={busy} onConfirm={onDelete} onClose={onClose}>
      {name && <>The result of <span className="font-medium text-ink">{name}</span> will be gone. </>}
      This also removes the notes and shared links, and it cannot be undone.
    </ConfirmDialog>
  );
}
