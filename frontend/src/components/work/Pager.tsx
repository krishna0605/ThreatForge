import { ArrowLeft, ArrowRight } from 'lucide-react';
import { plural } from '@/lib/format';

interface Props {
  page: number;
  perPage: number;
  total: number;
  /** One of the things that are listed. */
  what: string;
  many?: string;
  onTurn: (page: number) => void;
}

/** How many there are, and the way to the next page. */
export default function Pager({ page, perPage, total, what, many, onTurn }: Props) {
  const pages = Math.ceil(total / perPage);
  return (
    <nav aria-label="Pages" className="flex min-h-16 items-center justify-between gap-4 border-t border-line px-5 py-3">
      <p className="tabular-nums">
        {pages > 1 && `${(page - 1) * perPage + 1} to ${Math.min(page * perPage, total)} of `}
        {plural(total, what, many)}
      </p>
      {pages > 1 && (
        <div className="flex gap-1">
          <button type="button" aria-label="Previous page" disabled={page <= 1} onClick={() => onTurn(page - 1)} className="tool disabled:cursor-default disabled:bg-transparent disabled:text-line">
            <ArrowLeft size={18} strokeWidth={1.75} />
          </button>
          <button type="button" aria-label="Next page" disabled={page >= pages} onClick={() => onTurn(page + 1)} className="tool disabled:cursor-default disabled:bg-transparent disabled:text-line">
            <ArrowRight size={18} strokeWidth={1.75} />
          </button>
        </div>
      )}
    </nav>
  );
}
