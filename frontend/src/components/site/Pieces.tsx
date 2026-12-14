import { Plus } from 'lucide-react';

export function Folds({ items }: { items: { title: string; body: React.ReactNode }[] }) {
  return (
    <div className="border-b border-line">
      {items.map(({ title, body }, i) => (
        <details key={title} className="fold border-line not-first:border-t" open={i === 0}>
          <summary className="heading flex items-center justify-between gap-4 py-5 text-ink hover:text-accent">
            {title}
            <Plus size={18} strokeWidth={1.75} className="shrink-0 text-accent" />
          </summary>
          <div className="max-w-[62ch] pb-6">{body}</div>
        </details>
      ))}
    </div>
  );
}

export function Facts({ head, rows, caption }: { head: string[]; rows: React.ReactNode[][]; caption: string }) {
  return (
    <div role="region" aria-label={caption} tabIndex={0} className="overflow-x-auto rounded-xl border border-line print:break-inside-avoid">
      <table className="facts">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr>
            {head.map((label) => (
              <th key={label} scope="col">
                {label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>
              {row.map((cell, j) => (
                <td key={j}>{cell}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Timeline({ items }: { items: { when: string; title: string; body: string }[] }) {
  return (
    <ol>
      {items.map(({ when, title, body }) => (
        <li key={title} className="group relative grid gap-x-6 gap-y-1 pb-10 pl-7 last:pb-0 sm:grid-cols-[120px_1fr]">
          <span aria-hidden className="absolute top-2.5 left-0 size-2.5 rounded-full bg-accent" />
          <span aria-hidden className="absolute top-7 bottom-0 left-[4.5px] w-px bg-line group-last:hidden" />
          <span className="font-medium text-accent">{when}</span>
          <div>
            <h3 className="heading">{title}</h3>
            <p className="mt-1 max-w-[56ch]">{body}</p>
          </div>
        </li>
      ))}
    </ol>
  );
}

/** Two columns: a short statement on the left, the detail on the right. */
export function Split({
  id,
  title,
  lead,
  aside,
  children,
}: {
  id?: string;
  title: React.ReactNode;
  lead?: string;
  aside?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <section id={id} className="wrap grid items-start gap-x-[7%] gap-y-10 py-20 lg:grid-cols-[1fr_1.3fr] lg:py-28">
      <div>
        <h2 className="title">{title}</h2>
        {lead && <p className="lead mt-5 max-w-[42ch]">{lead}</p>}
        {aside && <div className="mt-6">{aside}</div>}
      </div>
      <div className="min-w-0">{children}</div>
    </section>
  );
}
