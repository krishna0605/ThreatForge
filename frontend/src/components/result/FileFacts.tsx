'use client';

import { useState } from 'react';
import { Check, Copy } from 'lucide-react';
import { randomnessOf } from '@/lib/evidence';
import { duration, fileSize, fullDate } from '@/lib/format';
import type { ScanDetail } from '@/lib/scans';

export function CopyButton({ text, label }: { text: string; label: string }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    await navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };
  const Icon = copied ? Check : Copy;
  return (
    <button type="button" onClick={copy} className="link shrink-0 print:hidden">
      <Icon size={16} strokeWidth={1.75} />
      <span aria-live="polite">{copied ? 'Copied' : label}</span>
    </button>
  );
}

export function FactList({ items, className = '' }: { items: [string, React.ReactNode][]; className?: string }) {
  return (
    <dl className={`divide-y divide-line ${className}`}>
      {items
        .filter(([, value]) => value !== null && value !== undefined && value !== '')
        .map(([name, value]) => (
          <div key={name} className="grid grid-cols-[minmax(110px,0.8fr)_2fr] gap-x-6 py-2.5 first:pt-0 last:pb-0">
            <dt className="text-mute">{name}</dt>
            <dd className="min-w-0 text-ink tabular-nums [overflow-wrap:anywhere]">{value}</dd>
          </div>
        ))}
    </dl>
  );
}

export function FileFacts({ scan }: { scan: ScanDetail }) {
  const file = scan.files[0];
  const about = scan.checks.find((check) => check.id === 'file')?.result;
  if (!file) return <p>The file details are missing.</p>;
  const hash = file.file_hash_sha256;
  return (
    <>
      <FactList
        items={[
          ['Name', file.filename],
          ['Kind', scan.kind_label],
          ['Contents', about?.magic_description],
          ['Size', file.file_size === null ? null : `${fileSize(file.file_size)} (${file.file_size.toLocaleString()} bytes)`],
          ['Type', file.mime_type],
          ['Randomness', randomnessOf(scan)],
          ['Scanned', fullDate(scan.created_at)],
          ['Took', duration(scan.duration_seconds)],
          ['Scan ID', <code key="id" className="font-mono text-[0.8125rem]">{scan.id}</code>],
        ]}
      />
      {hash && (
        <div className="mt-4 rounded-[10px] bg-soft p-3.5 print:break-inside-avoid">
          <div className="flex items-center justify-between gap-4">
            <span className="text-mute">SHA-256</span>
            <CopyButton text={hash} label="Copy" />
          </div>
          <code className="mt-1 block font-mono text-[0.8125rem] leading-5 break-all text-ink">{hash}</code>
        </div>
      )}
    </>
  );
}
