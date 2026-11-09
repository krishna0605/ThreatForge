'use client';

import Link from 'next/link';
import { useState } from 'react';
import { ArrowUpRight, ChartSpline, Code2, MapPin } from 'lucide-react';
import { Facts } from './Pieces';

const TABS = [
  { label: 'Scan activity', icon: ChartSpline },
  { label: 'YARA rules', icon: Code2 },
  { label: 'Threat map', icon: MapPin },
];

const ACTIVITY = {
  Week: { labels: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'], scans: [44, 65, 102, 76, 91, 61, 79], flagged: [6, 9, 21, 8, 12, 5, 9] },
  Month: { labels: ['Week 1', 'Week 2', 'Week 3', 'Week 4'], scans: [318, 468, 392, 524], flagged: [41, 70, 52, 77] },
};

const [W, H, LEFT, BASE] = [1000, 300, 44, 262];

/** A smooth line through every point that never overshoots a value. */
function curve(points: [number, number][]) {
  return points.reduce((path, [x, y], i) => {
    if (!i) return `M${x} ${y}`;
    const [px, py] = points[i - 1];
    const mid = (px + x) / 2;
    return `${path}C${mid} ${py} ${mid} ${y} ${x} ${y}`;
  }, '');
}

function Activity() {
  const [period, setPeriod] = useState<keyof typeof ACTIVITY>('Week');
  const [active, setActive] = useState<number | null>(null);
  const { labels, scans, flagged } = ACTIVITY[period];
  const step = period === 'Week' ? 40 : 200;
  const top = Math.ceil(Math.max(...scans) / step) * step;
  const x = (i: number) => LEFT + 24 + (i * (W - LEFT - 48)) / (labels.length - 1);
  const y = (value: number) => BASE - (value / top) * (BASE - 16);
  const line = (values: number[]) => curve(values.map((value, i) => [x(i), y(value)]));
  const shown = active ?? scans.indexOf(Math.max(...scans));

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <p className="text-[0.9375rem]" aria-live="polite">
          <span className="font-medium text-ink">{labels[shown]}</span>
          <span className="ml-4 tabular-nums">{scans[shown]} scans</span>
          <span className="ml-4 tabular-nums">{flagged[shown]} flagged</span>
        </p>
        <div role="group" aria-label="Period" className="flex rounded-[10px] border border-line p-1">
          {(['Week', 'Month'] as const).map((name) => (
            <button
              key={name}
              type="button"
              aria-pressed={period === name}
              onClick={() => {
                setPeriod(name);
                setActive(null);
              }}
              className="h-8 rounded-md px-4 text-[0.9375rem] hover:text-accent aria-pressed:bg-tint aria-pressed:font-medium aria-pressed:text-accent"
            >
              {name}
            </button>
          ))}
        </div>
      </div>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        role="img"
        aria-label={`Scans per ${period === 'Week' ? 'day' : 'week'}: ${labels.map((name, i) => `${name} ${scans[i]}, ${flagged[i]} flagged`).join('; ')}`}
        className="mt-6 w-full overflow-visible"
        onPointerLeave={() => setActive(null)}
      >
        {Array.from({ length: top / step + 1 }, (_, i) => i * step).map((value) => (
          <g key={value}>
            <path d={`M${LEFT} ${y(value)}H${W}`} stroke="var(--line)" />
            <text x={LEFT - 12} y={y(value) + 4} textAnchor="end" fill="var(--mute)" fontSize="13" className="tabular-nums">
              {value}
            </text>
          </g>
        ))}
        <path d={`${line(scans)}V${BASE}H${x(0)}Z`} fill="var(--accent)" opacity=".09" />
        <path d={line(scans)} fill="none" stroke="var(--accent)" strokeWidth="2.5" strokeLinecap="round" />
        <path d={line(flagged)} fill="none" stroke="var(--mute)" strokeWidth="1.5" strokeDasharray="1 5" strokeLinecap="round" />
        <path d={`M${x(shown)} 16V${BASE}`} stroke="var(--accent)" opacity=".35" />
        <circle cx={x(shown)} cy={y(scans[shown])} r="5.5" fill="var(--surface)" stroke="var(--accent)" strokeWidth="2.5" />
        <circle cx={x(shown)} cy={y(flagged[shown])} r="4" fill="var(--surface)" stroke="var(--mute)" strokeWidth="2" />
        {labels.map((name, i) => (
          <g key={name}>
            <text
              x={x(i)}
              y={H - 10}
              textAnchor="middle"
              fontSize="13"
              fill={i === shown ? 'var(--ink)' : 'var(--mute)'}
            >
              {name}
            </text>
            <rect
              x={x(i) - (W - LEFT) / labels.length / 2}
              width={(W - LEFT) / labels.length}
              height={H}
              fill="transparent"
              onPointerEnter={() => setActive(i)}
              onPointerDown={() => setActive(i)}
            />
          </g>
        ))}
      </svg>
      <p className="mt-3 flex gap-6 text-sm text-mute">
        <span className="flex items-center gap-2">
          <span className="h-0.5 w-5 rounded bg-accent" />
          Files scanned
        </span>
        <span className="flex items-center gap-2">
          <span className="w-5 border-t-2 border-dotted border-mute" />
          Files flagged
        </span>
      </p>
    </>
  );
}

const RULES: [string, string, number][] = [
  ['Packed_Section', 'File structure', 12],
  ['Unusual_Import', 'Executable', 7],
  ['Document_Macro', 'Office document', 5],
  ['Script_Indicator', 'Script', 3],
];

function Rules() {
  return (
    <div className="grid gap-8 lg:grid-cols-[1.25fr_1fr]">
      <Facts
        caption="Sample rule matches"
        head={['Rule', 'Looks at', 'Matches']}
        rows={RULES.map(([name, looksAt, matches]) => [
          <code key="name" className="font-mono text-sm">
            {name}
          </code>,
          looksAt,
          matches,
        ])}
      />
      <div>
        <h4 className="font-medium">Write your own</h4>
        <p className="mt-2">
          Each rule describes a pattern to look for. ThreatForge comes with a set of rules, and you can add your own. Try a
          rule on a text or a file before you turn it on.
        </p>
        <pre className="mt-4 overflow-x-auto rounded-xl bg-soft p-4 font-mono text-[0.8125rem] leading-6 text-ink">
          {`rule Packed_Section {
  strings:
    $upx = "UPX0"
  condition:
    uint16(0) == 0x5A4D and $upx
}`}
        </pre>
      </div>
    </div>
  );
}

const PLACES: { city: string; lon: number; lat: number; alerts: number }[] = [
  { city: 'Mumbai', lon: 72.87, lat: 19.08, alerts: 15 },
  { city: 'London', lon: -0.12, lat: 51.51, alerts: 12 },
  { city: 'New York', lon: -74, lat: 40.7, alerts: 9 },
  { city: 'Singapore', lon: 103.82, lat: 1.35, alerts: 8 },
  { city: 'Sydney', lon: 151.2, lat: -33.8, alerts: 7 },
  { city: 'São Paulo', lon: -46.63, lat: -23.55, alerts: 5 },
];

function ThreatMap() {
  const [active, setActive] = useState(0);
  return (
    <div className="grid items-center gap-8 lg:grid-cols-[1fr_260px]">
      <div className="relative aspect-[1000/458]">
        <div aria-hidden className="absolute inset-0 bg-accent/20 [mask:url(/art/world.svg)_center/contain_no-repeat]" />
        {PLACES.map(({ city, lon, lat }, i) => (
          <span
            key={city}
            aria-hidden
            className={`absolute size-3 -translate-1/2 rounded-full border-2 border-surface transition-shadow ${
              i === active ? 'z-10 bg-brand shadow-[0_0_0_6px_color-mix(in_srgb,var(--accent)_28%,transparent)]' : 'bg-accent'
            }`}
            style={{ left: `${(lon + 180) / 3.6}%`, top: `${((85 - lat) / 165) * 100}%` }}
          />
        ))}
      </div>
      <ul className="divide-y divide-line">
        {PLACES.map(({ city, alerts }, i) => (
          <li key={city}>
            <button
              type="button"
              aria-pressed={i === active}
              onClick={() => setActive(i)}
              onPointerEnter={() => setActive(i)}
              className="flex h-11 w-full items-center justify-between px-1 text-left hover:text-accent aria-pressed:font-medium aria-pressed:text-accent"
            >
              {city}
              <span className="tabular-nums">{alerts}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function WorkspacePreview() {
  const [tab, setTab] = useState(0);
  return (
    <>
      <div role="group" aria-label="Workspace preview" className="mt-8 flex gap-1 overflow-x-auto border-b border-line">
        {TABS.map(({ label, icon: Icon }, i) => (
          <button
            key={label}
            type="button"
            aria-pressed={tab === i}
            onClick={() => setTab(i)}
            className="-mb-px flex h-12 shrink-0 items-center gap-2 border-b-2 border-transparent px-4 font-medium hover:text-accent aria-pressed:border-accent aria-pressed:text-accent"
          >
            <Icon size={18} strokeWidth={1.75} />
            {label}
          </button>
        ))}
      </div>
      <div className="panel mt-8 p-5 sm:p-8">
        <div key={tab} className="appear min-h-[372px]">
          {tab === 0 ? <Activity /> : tab === 1 ? <Rules /> : <ThreatMap />}
        </div>
      </div>
      <div className="mt-5 flex flex-wrap items-center justify-between gap-4 text-[0.9375rem]">
        <p className="text-mute">The figures shown here are sample data.</p>
        <Link href="/documentation/detection" className="link">
          How detection works
          <ArrowUpRight size={16} strokeWidth={1.75} />
        </Link>
      </div>
    </>
  );
}
