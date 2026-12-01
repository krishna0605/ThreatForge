import { CircleAlert, type LucideIcon } from 'lucide-react';

export function PageTitle({ title, note, children }: { title: string; note?: string; children?: React.ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-x-6 gap-y-4">
      <div>
        <h1 className="page-title">{title}</h1>
        {note && <p className="mt-1">{note}</p>}
      </div>
      {children && <div className="flex flex-wrap gap-2">{children}</div>}
    </div>
  );
}

interface BlankProps {
  icon: LucideIcon;
  title: string;
  text: string;
  /** Nothing else is on the page, so this is its main heading. */
  alone?: boolean;
  children?: React.ReactNode;
}

/** Says why there is nothing to show, and what to do about it. */
export function Blank({ icon: Icon, title, text, alone, children }: BlankProps) {
  const Heading = alone ? 'h1' : 'h2';
  return (
    <div className="flex flex-col items-center px-6 py-14 text-center">
      <span className="stamp size-14 rounded-2xl">
        <Icon size={26} strokeWidth={1.6} />
      </span>
      <Heading className="mt-5 text-lg font-semibold tracking-[-0.02em]">{title}</Heading>
      <p className="mt-1 max-w-[46ch]">{text}</p>
      {children && <div className="mt-5 flex flex-wrap justify-center gap-3">{children}</div>}
    </div>
  );
}

export function LoadFailed({ what, retry }: { what: string; retry: () => void }) {
  return (
    <div role="alert">
      <Blank icon={CircleAlert} title={`${what} did not load`} text="The server did not answer. It may be starting, which can take up to a minute.">
        <button type="button" onClick={retry} className="btn btn-quiet btn-small">
          Try again
        </button>
      </Blank>
    </div>
  );
}
