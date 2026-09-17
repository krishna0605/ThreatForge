'use client';

import { useRef, useState } from 'react';
import { ArrowRight, FileCode2 } from 'lucide-react';

const STEPS = [
  { title: 'Select the evidence', body: 'Choose a program, image or traffic capture. The file type decides which checks apply.' },
  { title: 'Run the checks', body: 'For a program, compare file structure, YARA signatures and the model’s prediction.' },
  { title: 'Read the report', body: 'See why the file was flagged before deciding what to investigate.' },
];

function Rows({ rows }: { rows: [string, string, 'plain' | 'flagged' | 'clear'][] }) {
  const tone = { plain: 'text-ink', flagged: 'text-caution', clear: 'text-good' };
  return (
    <dl className="divide-y divide-line border-y border-line text-[0.9375rem]">
      {rows.map(([name, value, kind]) => (
        <div key={name} className="flex justify-between gap-6 py-2.5">
          <dt>{name}</dt>
          <dd className={`text-right font-medium tabular-nums ${tone[kind]}`}>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

export default function Walkthrough() {
  const [step, setStep] = useState(0);
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);
  const next = () => {
    setStep(step + 1);
    buttons.current[step + 1]?.focus({ preventScroll: true });
  };

  return (
    <div className="wrap grid items-center gap-x-[7%] gap-y-10 py-20 lg:grid-cols-[1fr_1.3fr] lg:py-28">
      <div>
        <h2 className="title">
          Inside a <em>scan</em>
        </h2>
        <p className="lead mt-5 max-w-[38ch]">Follow a sample file from the first check to the final report.</p>
        <ol className="mt-8 space-y-2">
          {STEPS.map(({ title, body }, i) => (
            <li key={title}>
              <button
                ref={(node) => {
                  buttons.current[i] = node;
                }}
                type="button"
                aria-pressed={step === i}
                onClick={() => setStep(i)}
                className="group flex w-full items-start gap-4 rounded-xl p-4 text-left hover:bg-tint aria-pressed:bg-tint"
              >
                <span className="grid size-8 shrink-0 place-items-center rounded-full border border-line bg-surface font-medium text-accent tabular-nums group-aria-pressed:border-transparent group-aria-pressed:bg-brand group-aria-pressed:text-white">
                  {i + 1}
                </span>
                <span>
                  <span className="heading block text-ink">{title}</span>
                  <span className="mt-0.5 block text-body">{body}</span>
                </span>
              </button>
            </li>
          ))}
        </ol>
      </div>

      <div className="dots flex min-h-[472px] items-center self-stretch rounded-[20px] p-4 sm:p-10" aria-live="polite">
        <div key={step} className="panel appear w-full p-5 sm:p-7">
          <div className="flex items-center gap-4">
            <span className="grid size-12 shrink-0 place-items-center rounded-[10px] bg-tint text-accent">
              <FileCode2 size={24} strokeWidth={1.5} />
            </span>
            <div>
              <h3 className="heading">{step === 2 ? 'High risk' : 'atlas.exe'}</h3>
              <p className="text-mute text-[0.9375rem]">
                {step === 2 ? 'atlas.exe, scanned in 4.2 seconds' : 'Sample file, 832 KB'}
              </p>
            </div>
            {step === 2 && (
              <p className="ml-auto text-right leading-none">
                <span className="text-[1.75rem] font-medium text-caution tabular-nums">71</span>
                <span className="mt-1 block text-sm text-mute">of 100</span>
              </p>
            )}
          </div>
          <div className="mt-5">
            {step === 0 && (
              <>
                <Rows
                  rows={[
                    ['Format', 'Windows executable', 'plain'],
                    ['Checks that apply', 'Structure, entropy, YARA, model', 'plain'],
                    ['Checks that do not', 'Hidden data, network traffic', 'plain'],
                  ]}
                />
                <p className="mt-4 text-[0.9375rem]">ThreatForge reads the file’s structure without running the program.</p>
              </>
            )}
            {step === 1 && (
              <Rows
                rows={[
                  ['File details and SHA-256', 'Recorded', 'plain'],
                  ['Program headers', 'No unusual sections', 'clear'],
                  ['Entropy', '7.62 of 8, high', 'flagged'],
                  ['YARA rules', '2 matches', 'flagged'],
                  ['Model prediction', 'Suspicious, 68%', 'flagged'],
                ]}
              />
            )}
            {step === 2 && (
              <>
                <h4 className="font-medium">Why it was flagged</h4>
                <ol className="mt-2 space-y-2 text-[0.9375rem]">
                  <li>
                    <strong className="font-medium">Two rules matched:</strong> <code className="font-mono text-sm">Packed_Section</code>{' '}
                    and <code className="font-mono text-sm">Unusual_Import</code>
                  </li>
                  <li>
                    <strong className="font-medium">The model agrees:</strong> 68% likely to be malware
                  </li>
                  <li>
                    <strong className="font-medium">The contents look compressed,</strong> which can hide code
                  </li>
                </ol>
                <h4 className="mt-5 font-medium">What to do next</h4>
                <p className="mt-1 text-[0.9375rem]">Check who published the file before anyone opens it.</p>
              </>
            )}
          </div>
          {step < 2 && (
            <button type="button" onClick={next} className="btn btn-main btn-small mt-6">
              {step === 0 ? 'Run sample checks' : 'Read sample report'}
              <ArrowRight size={16} strokeWidth={1.75} />
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
