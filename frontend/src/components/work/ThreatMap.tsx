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
    <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_340px]">
      <section aria-label="Map" className="panel p-4 md:p-6">
        <WorldMap counts={new Map(data.countries.map(({ code, addresses }) => [code, addresses.length]))} chosen={current.code} onChoose={setChosen} />
        <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm">
          {STEPS.toReversed().map(({ from, label }) => (
            <span key={from} className="flex items-center gap-2">
              <span className="size-3 rounded-[4px]" style={{ background: shade(from) }} />
              {label}
            </span>
          ))}
          <span className="text-mute">addresses per country</span>
        </div>
        <p className="mt-3 text-sm text-mute">
          {plural(data.address_count, 'address', 'addresses')} in {plural(data.file_count, 'file')}. The country is an estimate, and an address in a file is not proof of an attack.
        </p>
      </section>

      <section aria-label="Countries" className="panel p-2">
        <ul>
          {groups.map(({ code, name, addresses }) => (
            <li key={code}>
              <button type="button" aria-expanded={code === current.code} onClick={() => setChosen(code)} className={`menu-item ${code === current.code ? 'bg-tint text-accent' : ''}`}>
                <span className="min-w-0 flex-1 truncate font-medium">{name}</span>
                <span className="text-mute tabular-nums">{addresses.length}</span>
              </button>
              {code === current.code && <Addresses addresses={addresses} />}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

function Addresses({ addresses }: { addresses: FoundAddress[] }) {
  return (
    <ul className="max-h-80 space-y-3 overflow-y-auto px-3 pt-2 pb-4">
      {addresses.map(({ address, files, file_count }) => (
        <li key={address}>
          <span className="font-mono text-sm text-ink">{address}</span>
          {files.map(({ scan_id, filename }) => (
            <Link key={scan_id} href={`/scans/${scan_id}`} className="block truncate text-sm text-accent hover:underline">
              {filename}
            </Link>
          ))}
          {file_count > files.length && <span className="block text-sm text-mute">and {file_count - files.length} more</span>}
        </li>
      ))}
    </ul>
  );
}

/** The list beside the map says the same, so screen readers and the keyboard skip the drawing. */
function WorldMap({ counts, chosen, onChoose }: { counts: Map<string, number>; chosen: string; onChoose: (code: string) => void }) {
  const { data: world, isError } = useOutlines();
  if (isError) return <p className="py-10 text-center">The drawing of the map did not load. The list has the same information.</p>;
  if (!world) return <div className="aspect-[1000/440]" />;
  const look = (code: string) => {
    const count = counts.get(code) ?? 0;
    return {
      fill: shade(count),
      stroke: code === chosen ? 'var(--ink)' : 'var(--surface)',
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
