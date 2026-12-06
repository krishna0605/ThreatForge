import Link from 'next/link';
import { ArrowRight, ChartNoAxesColumn, Database, FileCog, FileImage, FlaskConical, Lightbulb, Network, TriangleAlert, type LucideIcon } from 'lucide-react';
import { exactly, SCANNER_MODELS } from '@/lib/research';

const ICONS: Record<string, LucideIcon> = { programs: FileCog, pictures: FileImage, connections: Network };
const KINDS: Record<string, string> = { programs: 'program', pictures: 'image', connections: 'capture' };

const PARTS = [
  { href: '/research/results', name: 'Results', about: 'Models compared on the same data', icon: ChartNoAxesColumn },
  { href: '/research/error-analysis', name: 'Mistakes', about: 'What they missed, and false alarms', icon: TriangleAlert },
  { href: '/research/explainability', name: 'Explanations', about: 'What moved a single answer', icon: Lightbulb },
  { href: '/research/experiments', name: 'Experiments', about: 'Every run, and when it was made', icon: FlaskConical },
  { href: '/research/datasets', name: 'Datasets', about: 'Where the test data comes from', icon: Database },
];

const COLUMNS = 'grid gap-x-6 gap-y-3 px-1.5 max-sm:px-0 md:grid-cols-[minmax(0,1fr)_112px_112px_160px]';

export default function Overview() {
  return (
    <>
      <section aria-labelledby="scanner-models" className="panel sheet">
        <h2 id="scanner-models" className="heading">
          The models in the scanner
        </h2>
        <p className="mt-1 max-w-[72ch] pb-5">
          Tested on data they had never seen. Found means rated at least suspicious.{' '}
          <Link href="/documentation#trust" className="text-accent underline underline-offset-4">
            How far to trust them
          </Link>
        </p>
        <div aria-hidden className={`border-b border-line pb-3 text-[0.8125rem] text-mute max-md:hidden ${COLUMNS}`}>
          <span>Model</span>
          <span>Found</span>
          <span>False alarms</span>
          <span>Tested on</span>
        </div>
        <ul className="divide-y divide-line">
          {SCANNER_MODELS.map(({ key, name, about, found, falseAlarms, judged }) => {
            const Icon = ICONS[key];
            return (
              <li key={key} className={`items-center py-4 ${COLUMNS}`}>
                <div className="flex gap-3.5">
                  <span data-kind={KINDS[key]} className="stamp">
                    <Icon size={20} strokeWidth={1.75} />
                  </span>
                  <div>
                    <h3 className="font-medium">{name}</h3>
                    <p className="max-w-[60ch]">{about}</p>
                  </div>
                </div>
                <dl className="contents max-md:flex max-md:flex-wrap max-md:gap-x-7 max-md:gap-y-2 max-md:pl-14">
                  <Fact name="Found" value={exactly(found)} strong />
                  <Fact name="False alarms" value={exactly(falseAlarms)} strong />
                  <Fact name="Tested on" value={judged} />
                </dl>
              </li>
            );
          })}
        </ul>
      </section>

      <section aria-labelledby="experiments" className="mt-9">
        <h2 id="experiments" className="heading">
          Experiments
        </h2>
        <p className="mt-1 max-w-[72ch]">Other ways to find threats, tried on public data and kept here with their mistakes. The scanner does not use these models.</p>
        <ul className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {PARTS.map(({ href, name, about, icon: Icon }) => (
            <li key={href} className="panel group relative flex items-center gap-3.5 p-5 transition-colors hover:border-accent">
              <span className="stamp">
                <Icon size={20} strokeWidth={1.75} />
              </span>
              <div className="min-w-0 flex-1">
                <h3 className="font-medium">
                  <Link href={href} className="after:absolute after:inset-0">
                    {name}
                  </Link>
                </h3>
                <p className="text-[0.875rem] leading-5">{about}</p>
              </div>
              <ArrowRight size={18} strokeWidth={1.75} className="shrink-0 text-accent" />
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}

function Fact({ name, value, strong }: { name: string; value: string; strong?: boolean }) {
  return (
    <div>
      <dt className="text-[0.8125rem] text-mute md:sr-only">{name}</dt>
      <dd className={strong ? 'text-lg font-semibold tracking-[-0.02em] whitespace-nowrap text-ink tabular-nums' : 'tabular-nums'}>{value}</dd>
    </div>
  );
}
