import { CircleAlert, CircleCheck, CircleDashed, CircleX, LoaderCircle, OctagonAlert, type LucideIcon } from 'lucide-react';
import { describeResult, SCORE_RANGES, shownScore, toneFill, toneText, type RatedScan } from '@/lib/scanResult';

const ICONS: Record<string, LucideIcon> = {
  Clean: CircleCheck,
  Suspicious: CircleAlert,
  Malicious: OctagonAlert,
  Incomplete: CircleDashed,
  Scanning: LoaderCircle,
  Failed: CircleX,
};

/** The verdict in one word. The icon and the word carry the meaning, the color only supports it. */
export function VerdictTag({ scan, className = '' }: { scan: RatedScan; className?: string }) {
  const { label, tone } = describeResult(scan);
  const Icon = ICONS[label] ?? CircleDashed;
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-[0.8125rem] leading-5 font-medium whitespace-nowrap ${toneFill[tone]} ${toneText[tone]} ${className}`}>
      <Icon size={15} strokeWidth={1.9} className={`shrink-0 ${label === 'Scanning' ? 'animate-spin' : ''}`} />
      {label}
    </span>
  );
}

const FILL = ['bg-good', 'bg-caution', 'bg-danger'];

/** Where the score sits between clean and malicious. */
export function ScoreScale({ scan }: { scan: RatedScan }) {
  const score = shownScore(scan);
  if (score === null) return null;
  return (
    <div>
      <p className="flex items-baseline gap-2">
        <span className="text-[2.5rem] leading-none font-[560] tracking-[-0.03em] text-ink tabular-nums">{score}</span>
        <span className="text-mute">of 100</span>
      </p>
      <div aria-hidden className="relative mt-4 flex gap-0.5 [print-color-adjust:exact]">
        {SCORE_RANGES.map(({ from, to, label }, i) => (
          <div key={label} style={{ flexGrow: to - from + 1 }} className="basis-0">
            <span
              className={`block h-1.5 ${i === 0 ? 'rounded-l-full' : ''} ${i === 2 ? 'rounded-r-full' : ''} ${FILL[i]} ${score >= from && score <= to ? '' : 'opacity-25'}`}
            />
            <span className="mt-2 block text-[0.8125rem] leading-4 text-mute">{label}</span>
          </div>
        ))}
        <span
          style={{ left: `${Math.min(Math.max(score, 1), 99)}%` }}
          className="absolute top-[-5px] size-4 -translate-x-1/2 rounded-full border-[3px] border-ink bg-surface"
        />
      </div>
    </div>
  );
}

// The colors for text are too dark for a wide line.
const RING = { good: 'stroke-[#1a9d74]', warning: 'stroke-[#d97706]', bad: 'stroke-[#dc4657]', neutral: 'stroke-mute' };
const AROUND = 2 * Math.PI * 27;

/** The score as a ring that fills up. A scan without a score has an empty ring. */
export function ScoreRing({ scan }: { scan: RatedScan }) {
  const score = shownScore(scan);
  const { tone } = describeResult(scan);
  return (
    <span className="relative grid size-[72px] shrink-0 place-items-center">
      <svg viewBox="0 0 64 64" aria-hidden className="absolute inset-0 -rotate-90">
        <circle cx="32" cy="32" r="27" fill="none" strokeWidth="5" className="stroke-line" />
        {!!score && (
          <circle cx="32" cy="32" r="27" fill="none" strokeWidth="5" strokeLinecap="round" className={RING[tone]} strokeDasharray={`${(AROUND * score) / 100} ${AROUND}`} />
        )}
      </svg>
      <span className="text-center text-[1.375rem] leading-none font-semibold tracking-[-0.03em] text-ink tabular-nums">
        {score ?? '–'}
        <span className="mt-0.5 block text-[0.6875rem] leading-none font-normal tracking-normal text-mute">{score === null ? 'no score' : '/100'}</span>
      </span>
    </span>
  );
}
