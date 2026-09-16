import { LOGO_PATH } from './artwork/gl';

export function Mark({ className = 'h-8 w-[30px]' }: { className?: string }) {
  return (
    <svg viewBox="0 0 38 40" fill="currentColor" aria-hidden="true" className={className}>
      <path d={LOGO_PATH} />
    </svg>
  );
}

export function Wordmark({ small = false }: { small?: boolean }) {
  return (
    <span className="inline-flex items-center gap-2 text-ink">
      <span className="text-accent">
        <Mark className={small ? 'h-6 w-[23px]' : 'h-[30px] w-[29px]'} />
      </span>
      <span className={`font-[650] tracking-[-0.035em] ${small ? 'text-lg' : 'text-[1.375rem]'}`}>ThreatForge</span>
    </span>
  );
}
