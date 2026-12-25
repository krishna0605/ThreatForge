'use client';

import { useState } from 'react';
import { Search } from 'lucide-react';
import { Facts } from '@/components/site/Pieces';
import {
  busiest, KNOWN_FILES_NOTE, knownFileFacts, matchesOf, MODEL_WORDS, PATTERNS, PORTS, SIGNATURE_NOTE, signatureFacts, TEXT_GROUPS,
} from '@/lib/evidence';
import { duration, fileSize, plural } from '@/lib/format';
import type { Check, Finding } from '@/lib/scans';
import { FactList } from './FileFacts';
import { SeverityTag } from './Findings';

/* Every check stores its own kind of result, so each has its own view here. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Result = any;
interface ViewProps {
  result: Result;
  /** The most entries to show in one list, for printed pages. */
  limit?: number;
}

export function CheckDetail({ check, limit }: { check: Check; limit?: number }) {
  const View = VIEWS[check.id];
  return View && check.result ? <View result={check.result} limit={limit} /> : null;
}

function Part({ title, note, inside = false, children }: { title: string; note?: string; inside?: boolean; children: React.ReactNode }) {
  return (
    <section className={inside ? '' : 'mt-8 first:mt-0 print:mt-4'}>
      <h3 className="font-medium">{title}</h3>
      {note && <p className="mt-1 max-w-[68ch]">{note}</p>}
      <div className="mt-3">{children}</div>
    </section>
  );
}

/** Two halves next to each other where there is room for both, which a printed report does not have. */
function Halves({ children }: { children: React.ReactNode }) {
  return (
    <div className="@container">
      <div className="grid grid-cols-1 gap-x-14 gap-y-8 print:gap-y-4 @4xl:grid-cols-2">{children}</div>
    </div>
  );
}

/** A value on a line from 0 to `max`, with an optional mark. */
function Gauge({ value, max, mark, left, right, label }: {
  value: number;
  max: number;
  mark?: { at: number; text: string };
  left: string;
  right: string;
  label: string;
}) {
  const percent = (part: number) => `${Math.min(100, Math.max(0, (part / max) * 100))}%`;
  return (
    <div role="img" aria-label={label} className={`max-w-xl [print-color-adjust:exact] ${mark ? 'pt-7' : ''}`}>
      <div className="relative h-2 rounded-full bg-line">
        <span className="block h-full rounded-full bg-accent" style={{ width: percent(value) }} />
        {mark && (
          <>
            <span className="absolute -inset-y-1.5 w-0.5 bg-ink" style={{ left: percent(mark.at) }} />
            <span className="absolute bottom-full mb-2 text-sm whitespace-nowrap text-ink" style={{ right: `calc(100% - ${percent(mark.at)} - 2px)` }}>
              {mark.text}
            </span>
          </>
        )}
      </div>
      <div className="mt-2.5 flex justify-between text-sm text-mute">
        <span>{left}</span>
        <span>{right}</span>
      </div>
    </div>
  );
}

function Randomness({ result }: ViewProps) {
  return (
    <Halves>
      <div>
        <p className="mb-4 text-[2rem] leading-none font-[560] tracking-[-0.03em] text-ink tabular-nums">
          {result.entropy.toFixed(2)} <span className="text-base font-normal tracking-normal text-mute">of 8</span>
        </p>
        <Gauge
          value={result.entropy}
          max={8}
          mark={{ at: result.limit, text: `Limit ${result.limit}` }}
          left="Very regular"
          right="Random"
          label={`${result.entropy.toFixed(2)} of 8, the limit is ${result.limit}`}
        />
      </div>
      <p className="max-w-[68ch]">
        This measures how evenly the byte values are spread. Text sits around 4 to 5. Compressed and encrypted data comes
        close to 8, which is normal for pictures, archives and modern documents, but unusual for a program.
      </p>
    </Halves>
  );
}

function Malware({ result }: ViewProps) {
  const reasons: string[] = result.reasons ?? [];
  const { functions, libraries } = result.features ?? {};
  // Older scans were rated by an earlier model, which counted other things.
  const current = typeof functions === 'number';
  return (
    <Halves>
      <FactList
        items={[
          ['Answer', MODEL_WORDS[result.label] ?? result.label],
          ['Model score', `${Math.round(result.score)} of 100`],
          ['Model version', result.model_version],
          ['Windows functions', current ? `${functions.toLocaleString()} from ${libraries} ${libraries === 1 ? 'library' : 'libraries'}` : null],
        ]}
      />
      <div>
        <Gauge
          value={result.score}
          max={100}
          mark={{ at: 50, text: 'Suspicious from 50' }}
          left="Like ordinary programs"
          right="Like malware"
          label={`${Math.round(result.score)} of 100, suspicious from 50 and malicious from 80`}
        />
        {reasons.length > 0 && (
          <section className="mt-7 print:mt-4">
            <h3 className="font-medium">What raised the score</h3>
            <ul className="mt-2 list-disc space-y-1 pl-5">
              {reasons.map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
            </ul>
          </section>
        )}
      </div>
      <Part title="How far to trust it" inside>
        <p className="max-w-[68ch]">
          {current
            ? 'The model learned from half a million real programs, half of them malware. It reads the structure of the file and never runs it. It can still be wrong, so compare its answer with the other checks.'
            : 'An earlier model rated this program, and it also doubted many ordinary ones. Scan the file again for a better answer.'}
        </p>
      </Part>
    </Halves>
  );
}

function Signature({ result }: ViewProps) {
  const facts = signatureFacts(result);
  if (!facts.length) return null;
  return (
    <Halves>
      <FactList items={facts} />
      <p className="max-w-[68ch]">{SIGNATURE_NOTE}</p>
    </Halves>
  );
}

function KnownFiles({ result }: ViewProps) {
  return (
    <Halves>
      <FactList items={knownFileFacts(result)} />
      <p className="max-w-[68ch]">{KNOWN_FILES_NOTE}</p>
    </Halves>
  );
}

function Program({ result, limit = 40 }: ViewProps) {
  const sections: Result[] = result.sections ?? [];
  const libraries: Result[] = result.imports ?? [];
  if (!result.is_pe) return null;
  return (
    <>
      <FactList
        items={[
          ['Sections', sections.length],
          ['Libraries', libraries.length],
          ['Functions used', result.import_count],
          ['Starts at', <code key="entry" className="font-mono text-[0.875rem]">{result.entry_point}</code>],
          ['Loaded at', result.image_base && <code key="base" className="font-mono text-[0.875rem]">{result.image_base}</code>],
          ['Made with .NET', result.dotnet === undefined ? null : result.dotnet ? 'Yes' : 'No'],
        ]}
      />
      <Part title="Sections" note="The parts of the program file. Code with a randomness above 7.2 is packed or encrypted.">
        <Facts
          caption="Sections of the program"
          head={['Name', 'Size in the file', 'Size in memory', 'Randomness', 'Runs as code']}
          rows={sections.slice(0, limit).map(({ name, raw_size, virtual_size, entropy, executable }) => [
            <code key="name" className="font-mono text-[0.875rem]">{name || '(no name)'}</code>,
            fileSize(raw_size),
            fileSize(virtual_size),
            <span key="entropy" className={executable && entropy > 7.2 ? 'font-medium text-danger' : ''}>
              {entropy.toFixed(2)}
              {executable && entropy > 7.2 && ', packed'}
            </span>,
            executable ? 'Yes' : 'No',
          ])}
        />
      </Part>
      {libraries.length > 0 && (
        <Part title="Libraries" note="What the program borrows from Windows and other libraries. Up to 20 functions are listed for each.">
          <Facts
            caption="Libraries and functions"
            head={['Library', 'Functions']}
            rows={libraries.slice(0, limit).map(({ dll, functions }) => [
              dll,
              <span key="functions" className="font-mono text-[0.8125rem] leading-5">{functions.join(', ')}</span>,
            ])}
          />
        </Part>
      )}
    </>
  );
}

function Rules({ result, limit = 40 }: ViewProps) {
  const matches: Result[] = result.matches ?? [];
  const unreadable: string[] = result.unreadable_rules ?? [];
  return (
    <>
      <FactList
        items={[
          ['Rules used', result.rules_used],
          ['Rules matched', matches.length],
          ['Could not be read', unreadable.join(', ')],
        ]}
      />
      {matches.slice(0, limit).map((match) => (
        <Part key={match.rule_name} title={match.rule_name} note={match.description}>
          <div className="mb-3 flex flex-wrap items-center gap-3">
            <SeverityTag severity={match.severity as Finding['severity']} />
            {match.category && <span className="text-mute">{match.category}</span>}
          </div>
          <Matches rule={match} limit={limit} />
        </Part>
      ))}
    </>
  );
}

function Matches({ rule, limit }: { rule: Result; limit: number }) {
  const found = matchesOf(rule);
  if (!found.length) return <p>The rule matched the file as a whole, not a piece of text.</p>;
  return (
    <Facts
      caption={`What ${rule.rule_name} matched`}
      head={['What matched', 'Where in the file']}
      rows={found.slice(0, limit).map(([text, places]) => [
        <code key="text" className="font-mono text-[0.8125rem] leading-5 wrap-break-word text-ink">{text}</code>,
        places,
      ])}
    />
  );
}

function Lines({ items, limit }: { items: string[]; limit: number }) {
  return (
    <ul className="divide-y divide-line rounded-xl border border-line">
      {items.slice(0, limit).map((item, i) => (
        <li key={i} className="px-4 py-2 font-mono text-[0.8125rem] leading-5 break-all text-ink">
          {item.trim()}
        </li>
      ))}
      {items.length > limit && <li className="px-4 py-2 text-sm text-mute">and {items.length - limit} more</li>}
    </ul>
  );
}

const share = (part: number) => `${Math.round(part * 100)}%`;

function HiddenData({ result }: ViewProps) {
  const { dimensions, format } = result.features ?? {};
  const { bits, attached } = result;
  // Older scans only looked at how evenly the last bits are split, and were often wrong.
  if (!bits) {
    return (
      <>
        <FactList
          items={[
            ['Signs of hidden data', result.has_hidden_data ? 'Yes' : 'No'],
            ['Picture', dimensions && `${dimensions.width} × ${dimensions.height} pixels`],
            ['Model version', result.model_version],
          ]}
        />
        <Part title="How far to trust it">
          <p className="max-w-[68ch]">An earlier model checked this picture, and it was often wrong. Scan the file again for a better answer.</p>
        </Part>
      </>
    );
  }
  return (
    <Halves>
      <FactList
        items={[
          ['Signs of hidden data', result.has_hidden_data ? 'Yes' : 'No'],
          ['Picture', dimensions?.width && `${dimensions.width.toLocaleString()} × ${dimensions.height.toLocaleString()} pixels, ${format}`],
          ['After the picture', attached ? `${fileSize(attached.size)}, ${attached.kind}` : 'Nothing'],
          ['Model version', result.model_version],
        ]}
      />
      <Part
        inside
        title="Lowest bits of the colors"
        note="Hidden messages are often stored in the last bit of each color value, where the eye cannot see them. In an untouched picture this bit still follows the picture a little. A message breaks that."
      >
        {bits.checked ? (
          <>
            <Gauge
              value={bits.score}
              max={100}
              mark={{ at: 50, text: 'Suspicious from 50' }}
              left="Untouched"
              right="Data hidden"
              label={`${Math.round(bits.score)} of 100, suspicious from 50`}
            />
            <div className="mt-8 print:mt-4">
              <Facts
                caption="How much looks replaced, measured in three ways"
                head={['Method', 'Bits that look replaced']}
                rows={Object.entries(bits.methods as Record<string, number>).map(([method, part]) => [method, share(part)])}
              />
            </div>
          </>
        ) : (
          <p className="max-w-[68ch]">This could not be checked. {bits.reason}</p>
        )}
      </Part>
    </Halves>
  );
}

function Ranking({ title, counts, name, note, limit }: {
  title: string;
  counts?: Record<string, number>;
  name: string;
  note?: (key: string) => string | undefined;
  limit: number;
}) {
  const rows = busiest(counts);
  if (!rows.length) return null;
  const most = rows[0][1];
  return (
    <section className="min-w-0">
      <h3 className="font-medium">{title}</h3>
      <table className="mt-3 w-full text-left tabular-nums">
        <caption className="sr-only">{title}</caption>
        <thead className="sr-only">
          <tr>
            <th scope="col">{name}</th>
            <th scope="col">Packets</th>
          </tr>
        </thead>
        <tbody>
          {rows.slice(0, Math.min(limit, 6)).map(([key, count]) => (
            <tr key={key}>
              <td className="py-1.5 pr-4">
                <span className="font-mono text-[0.875rem] text-ink">{key}</span>
                {note?.(key) && <span className="ml-2 text-mute">{note(key)}</span>}
                <span aria-hidden className="mt-1.5 block h-1 rounded-full bg-accent" style={{ width: `${Math.max(1, (count / most) * 100)}%` }} />
              </td>
              <td className="w-20 py-1.5 text-right align-top">{count.toLocaleString()}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

interface Pattern {
  kind: string;
  title: string;
  from: string[];
  attack_like: number | null;
  connections: number;
  seconds: number;
}

function Network({ result, limit = 40 }: ViewProps) {
  const odd: string[] = result.suspicious_dns ?? [];
  const names: string[] = result.dns_queries ?? [];
  const patterns: Pattern[] | undefined = result.patterns;
  return (
    <>
      <FactList
        items={[
          ['Packets', result.packet_count?.toLocaleString()],
          ['Connections', result.unique_flows?.toLocaleString()],
          ['Length', result.seconds ? duration(result.seconds) : null],
          ['Average packet', result.avg_packet_size ? `${Math.round(result.avg_packet_size)} bytes` : null],
          ['Attacks', patterns ? patterns.length || 'None seen' : null],
          ['Unusual pattern', patterns ? null : result.is_anomalous ? 'Yes' : 'No'],
        ]}
      />
      {patterns && patterns.length > 0 && (
        <Part
          title="Attacks in this traffic"
          note="Attacks are recognized by counting who contacts whom, how often and how fast. A model then compares the connections with recorded attacks."
        >
          <Facts
            caption="Attacks in this traffic"
            head={['Kind', 'What happened', 'Like recorded attacks']}
            rows={patterns.slice(0, limit).map((pattern) => [
              PATTERNS[pattern.kind] ?? 'Unusual traffic',
              pattern.title,
              pattern.attack_like === null ? 'Nothing to compare' : share(pattern.attack_like),
            ])}
          />
        </Part>
      )}
      <div className="mt-8 grid gap-x-12 gap-y-8 md:grid-cols-2">
        <Ranking title="Protocols" name="Protocol" counts={result.protocols} limit={limit} />
        <Ranking title="Contacted ports" name="Port" counts={result.top_dst_ports} note={(port) => PORTS[port]} limit={limit} />
        <Ranking title="Sent by" name="Address" counts={result.top_src_ips} limit={limit} />
        <Ranking title="Sent to" name="Address" counts={result.top_dst_ips} limit={limit} />
      </div>
      {odd.length > 0 && (
        <Part title="Website names that look made up" note="Harmful programs often make up long random names to find their server.">
          <Lines items={odd} limit={limit} />
        </Part>
      )}
      {names.length > 0 && (
        <Part title="Website names that were looked up">
          <Lines items={names} limit={limit} />
        </Part>
      )}
    </>
  );
}

function Text({ result, limit }: ViewProps) {
  const [filter, setFilter] = useState('');
  const wanted = filter.trim().toLowerCase();
  const groups = TEXT_GROUPS.map(([key, title]) => ({
    title,
    all: (result[key] ?? []) as string[],
    shown: ((result[key] ?? []) as string[]).filter((line) => line.toLowerCase().includes(wanted)),
  })).filter(({ all }) => all.length);
  const total = groups.reduce((sum, { all }) => sum + all.length, 0);

  return (
    <>
      <p>
        {plural(result.total_strings, 'piece')} of readable text in the file.{' '}
        {total ? 'These say the most about what it does.' : 'None of it is an address, a command or a registry path.'}
      </p>
      {total > 8 && !limit && (
        <label className="relative mt-5 block max-w-sm">
          <Search size={16} strokeWidth={1.75} className="absolute top-1/2 left-3 -translate-y-1/2 text-mute" />
          <input
            type="search"
            value={filter}
            onChange={(event) => setFilter(event.target.value)}
            placeholder="Filter this list"
            aria-label="Filter this list"
            className="control w-full pl-9"
          />
        </label>
      )}
      {groups.map(({ title, shown }) =>
        shown.length ? (
          <Part key={title} title={`${title} (${shown.length})`}>
            <Lines items={shown} limit={limit ?? 100} />
          </Part>
        ) : null,
      )}
      {wanted && groups.every(({ shown }) => !shown.length) && <p className="mt-6">Nothing contains “{filter.trim()}”.</p>}
    </>
  );
}

const VIEWS: Record<string, React.ComponentType<ViewProps>> = {
  entropy: Randomness,
  malware: Malware,
  signature: Signature,
  known_files: KnownFiles,
  program: Program,
  rules: Rules,
  hidden_data: HiddenData,
  network: Network,
  strings: Text,
};
