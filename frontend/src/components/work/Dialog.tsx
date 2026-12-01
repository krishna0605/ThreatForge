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
      className="panel over appear w-[min(520px,calc(100vw-32px))]"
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

interface ConfirmProps {
  title: string;
  action: string;
  busy: boolean;
  onConfirm: () => void;
  onClose: () => void;
  children: React.ReactNode;
}

/** Asks before something is lost. */
export function ConfirmDialog({ title, action, busy, onConfirm, onClose, children }: ConfirmProps) {
  return (
    <Dialog title={title} onClose={onClose}>
      <div className="mt-2 [overflow-wrap:anywhere]">{children}</div>
      <div className="mt-6 flex flex-wrap justify-end gap-3">
        <button type="button" onClick={onClose} className="btn btn-quiet btn-small">
          Keep
        </button>
        <button type="button" onClick={onConfirm} aria-disabled={busy} className="btn btn-small bg-danger text-canvas">
          {action}
        </button>
      </div>
    </Dialog>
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
