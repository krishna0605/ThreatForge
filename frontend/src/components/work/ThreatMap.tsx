'use client';

import Link from 'next/link';
import { useState } from 'react';
import { Globe, Radio } from 'lucide-react';
import { plural } from '@/lib/format';
import { countryName, useOutlines, usePlaces, type FoundAddress, type Places } from '@/lib/threats';
import { Blank, LoadFailed, PageTitle } from './States';

const UNKNOWN = '?';
// How strongly a country is coloured, from one address to many.
const STEPS = [
  { from: 10, share: 100, label: '10 or more' },
  { from: 4, share: 68, label: '4 to 9' },
  { from: 1, share: 40, label: '1 to 3' },
];
const shade = (count: number) => {
  const step = STEPS.find(({ from }) => count >= from);
  return step ? `color-mix(in srgb, var(--accent) ${step.share}%, var(--surface))` : 'var(--line)';
};

export default function ThreatMap() {
  const { data, isError, refetch } = usePlaces();
  return (
    <>
      <PageTitle title="Threat map" note="Countries behind the internet addresses that were found in your files">
        <Link href="/threats/feed" className="btn btn-quiet btn-small">
          <Radio size={18} strokeWidth={1.75} />
          Threat feed
        </Link>
      </PageTitle>
      {isError && !data ? (
        <div className="panel">
          <LoadFailed what="The map" retry={refetch} />
        </div>
      ) : !data ? (
        <div role="status" aria-label="Loading the map" className="waiting h-[36rem] rounded-3xl" />
      ) : data.address_count ? (
        <Found data={data} />
      ) : (
        <div className="panel">
          <Blank icon={Globe} title="No addresses found yet" text="Programs, scripts and network captures often contain internet addresses. Scan one to see where they lead.">
            <Link href="/scans/new" className="btn btn-main btn-small">
              Scan a file
            </Link>
          </Blank>
        </div>
      )}
    </>
  );
}

function Found({ data }: { data: Places }) {
  const groups = [
    ...data.countries.map(({ code, addresses }) => ({ code, name: countryName(code), addresses })),
    ...(data.unknown.length ? [{ code: UNKNOWN, name: 'Unknown country', addresses: data.unknown }] : []),
  ];
  const [chosen, setChosen] = useState(groups[0].code);
  const current = groups.find(({ code }) => code === chosen) ?? groups[0];

  return (
    <section aria-label="Map" className="panel sheet">
      <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
        <h2 className="heading">
          {plural(data.address_count, 'address', 'addresses')} in {plural(data.file_count, 'file')}
        </h2>
        <p role="status" className="font-medium text-accent">
          {current.name}, {plural(current.addresses.length, 'address', 'addresses')}
        </p>
      </div>

      <div className="mx-auto my-5 max-w-[960px]">
        <WorldMap counts={new Map(data.countries.map(({ code, addresses }) => [code, addresses.length]))} chosen={current.code} onChoose={setChosen} />
      </div>
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-[0.8125rem] text-mute">
        {STEPS.toReversed().map(({ from, label }) => (
          <span key={from} className="flex items-center gap-2">
            <span className="size-3 rounded-[4px]" style={{ background: shade(from) }} />
            {label}
          </span>
        ))}
        <span>addresses per country</span>
      </div>

      <div className="mt-5 border-t border-line pt-4 pb-3.5">
        <div role="group" aria-label="Countries" className="-ml-1.5 flex flex-wrap gap-1">
          {groups.map(({ code, name, addresses }) => (
            <button key={code} type="button" aria-pressed={code === current.code} onClick={() => setChosen(code)} className="choice">
              {name}
              <span className="font-normal text-mute tabular-nums">{addresses.length}</span>
            </button>
          ))}
        </div>
        <Addresses name={current.name} addresses={current.addresses} />
        <p className="mt-5 max-w-[72ch] text-[0.8125rem] text-mute">The country is an estimate, and an address in a file is not proof of an attack.</p>
      </div>
    </section>
  );
}

const FIRST = 12;

function Addresses({ name, addresses }: { name: string; addresses: FoundAddress[] }) {
  const [open, setOpen] = useState('');
  const shown = open === name ? addresses : addresses.slice(0, FIRST);
  return (
    <>
      <ul aria-label={`Addresses in ${name}`} className="mt-4 grid grid-cols-1 gap-x-8 gap-y-5 px-1.5 sm:grid-cols-2 lg:grid-cols-3">
        {shown.map(({ address, files, file_count }) => (
          <li key={address} className="min-w-0">
            <span className="font-mono text-sm text-ink">{address}</span>
            {files.map(({ scan_id, filename }) => (
              <Link key={scan_id} href={`/scans/${scan_id}`} className="block truncate text-accent hover:underline">
                {filename}
              </Link>
            ))}
            {file_count > files.length && <span className="block text-mute">and {file_count - files.length} more</span>}
          </li>
        ))}
      </ul>
      {addresses.length > shown.length && (
        <button type="button" onClick={() => setOpen(name)} className="btn btn-quiet btn-small mt-5">
          Show all {addresses.length}
        </button>
      )}
    </>
  );
}

/** The list below the map says the same, so screen readers and the keyboard skip the drawing. */
function WorldMap({ counts, chosen, onChoose }: { counts: Map<string, number>; chosen: string; onChoose: (code: string) => void }) {
  const { data: world, isError } = useOutlines();
  if (isError) return <p className="py-10 text-center">The drawing of the map did not load. The list has the same information.</p>;
  if (!world) return <div className="aspect-[1000/440]" />;
  const look = (code: string) => {
    const count = counts.get(code) ?? 0;
    return {
      fill: shade(count),
      stroke: code === chosen ? 'var(--accent)' : 'var(--surface)',
      strokeWidth: code === chosen ? 1.5 : 0.75,
      ...(count > 0 && { onClick: () => onChoose(code), className: 'cursor-pointer' }),
      children: count > 0 ? <title>{`${countryName(code)}: ${plural(count, 'address', 'addresses')}`}</title> : undefined,
    };
  };
  // Outlines share borders, so the chosen country is drawn last.
  const shapes = world.shapes.toSorted(([a], [b]) => Number(a === chosen) - Number(b === chosen));
  return (
    <svg viewBox={`0 0 ${world.width} ${world.height}`} aria-hidden="true" className="block w-full">
      {shapes.map(([code, path], index) => (
        <path key={code || index} d={path} {...look(code)} />
      ))}
      {world.dots
        .filter(([code]) => counts.has(code))
        .map(([code, x, y]) => (
          <circle key={code} cx={x} cy={y} r={7} {...look(code)} />
        ))}
    </svg>
  );
}
