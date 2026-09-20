import Link from 'next/link';
import { Activity, ArrowUpRight, BookOpen, ChartNoAxesColumn, FileSearch, Images, ShieldCheck } from 'lucide-react';
import SphereArt from '@/components/site/artwork/SphereArt';
import { Folds, Split } from '@/components/site/Pieces';
import Plate from '@/components/site/Plate';
import Walkthrough from '@/components/site/Walkthrough';
import WorkspacePreview from '@/components/site/WorkspacePreview';

const SCAN_TYPES = [
  {
    kind: 'malware',
    icon: FileSearch,
    title: 'Malware',
    body: 'Check a program against YARA rules and a machine learning model, then see which patterns matched and how confident each check is.',
  },
  {
    kind: 'image',
    icon: Images,
    title: 'Hidden data in images',
    body: 'Look for pixel patterns that suggest something was tucked inside a PNG or JPEG, a technique called steganography.',
  },
  {
    kind: 'network',
    icon: Activity,
    title: 'Network anomalies',
    body: 'Read a packet capture for unusual volume, ports and connections, and for lookups to suspicious domains.',
  },
] as const;

const STACK = ['Python', 'FastAPI', 'PostgreSQL', 'Redis', 'YARA', 'scikit-learn', 'Docker'];

const ENGINE = [
  {
    title: 'Analysis pipeline',
    body: 'A background worker reads the file’s details and picks the checks that fit it. A network capture needs a traffic model; a program needs its headers read. The page never waits for a slow scan.',
  },
  {
    title: 'Identity and access',
    body: 'Sign in by email or Google, add two-factor codes, and see where your account is signed in. Database rules keep each person’s scans visible only to them.',
  },
  {
    title: 'API and integrations',
    body: 'The web app is built on the same REST API you can use. Queue a scan, poll its status and collect the report from your own tools.',
  },
  {
    title: 'Research and evaluation',
    body: 'Models are compared on held-out data. The guide shows where they do well, where they make mistakes and what changing a threshold costs.',
  },
];

function HeroChip({ icon: Icon, label, value, href, className }: {
  icon: typeof ShieldCheck;
  label: string;
  value: string;
  href: string;
  className: string;
}) {
  return (
    <Link href={href} className={`glass absolute flex items-center gap-3 rounded-[14px] py-3 pr-4 pl-3.5 hover:border-accent ${className}`}>
      <Icon size={20} strokeWidth={1.5} className="text-accent" />
      <span>
        <span className="block text-xs text-mute">{label}</span>
        <span className="block text-sm font-medium text-ink">{value}</span>
      </span>
    </Link>
  );
}

export default function HomePage() {
  return (
    <>
      <section className="relative -mt-[76px] overflow-hidden pt-[76px]">
        <div
          aria-hidden
          className="absolute inset-0 bg-[radial-gradient(56%_72%_at_76%_46%,color-mix(in_srgb,var(--accent)_10%,transparent),transparent)]"
        />
        <div className="wrap relative grid items-center lg:min-h-[min(760px,calc(100svh-76px))] lg:grid-cols-[0.92fr_1.08fr]">
          <div className="relative z-10 pt-16 text-center lg:py-16 lg:text-left">
            <h1 className="display lg:-mr-24">
              Threat detection, <em className="block lg:whitespace-nowrap">made clear</em>
            </h1>
            <p className="lead mx-auto mt-6 max-w-[34ch] lg:mx-0">
              Find malware, hidden data and unusual network traffic with machine learning and YARA rules.
            </p>
            <div className="mt-8 flex flex-wrap justify-center gap-3 lg:justify-start">
              <Link href="/signup" className="btn btn-main">
                Get started free
                <ArrowUpRight size={18} strokeWidth={1.75} />
              </Link>
              <Link href="/documentation" className="btn btn-quiet">
                <BookOpen size={18} strokeWidth={1.75} />
                Read the docs
              </Link>
            </div>
          </div>
          <div className="relative mx-auto mt-6 mb-8 w-full max-w-[560px] lg:-mr-10 lg:mt-0 lg:mb-0 lg:max-w-none">
            <SphereArt />
            <HeroChip
              icon={ShieldCheck}
              label="Sample scan"
              value="No threats found"
              href="#walkthrough"
              className="top-[12%] right-0 max-sm:hidden"
            />
            <HeroChip
              icon={ChartNoAxesColumn}
              label="Workspace"
              value="See the preview"
              href="#workspace"
              className="bottom-[15%] left-[2%] max-sm:hidden"
            />
          </div>
        </div>
      </section>

      <section aria-label="Built with" className="border-y border-line">
        <ul className="wrap flex flex-wrap items-center justify-center gap-x-10 gap-y-3 py-8 text-lg font-medium text-ink lg:justify-between">
          <li className="text-base font-normal text-mute">Built with</li>
          {STACK.map((name) => (
            <li key={name}>{name}</li>
          ))}
        </ul>
      </section>

      <section id="scan-types" className="wrap py-20 lg:py-28">
        <h2 className="title">
          What you can <em>scan</em>
        </h2>
        <ul className="mt-12 grid gap-5 md:grid-cols-3">
          {SCAN_TYPES.map(({ kind, icon: Icon, title, body }) => (
            <li key={kind}>
              <Link href="/documentation/detection" className="panel group block h-full p-6 hover:border-accent lg:p-8">
                <div className="mx-auto max-w-[300px]">
                  <Plate kind={kind}>
                    <Icon />
                  </Plate>
                </div>
                <h3 className="heading mt-8 flex items-center justify-between gap-3">
                  {title}
                  <ArrowUpRight size={18} strokeWidth={1.75} className="text-mute group-hover:text-accent" />
                </h3>
                <p className="mt-2">{body}</p>
              </Link>
            </li>
          ))}
        </ul>
      </section>

      <section id="walkthrough" className="border-y border-line bg-soft">
        <Walkthrough />
      </section>

      <section id="workspace" className="wrap py-20 lg:py-28">
        <h2 className="title">
          The analyst <em>workspace</em>
        </h2>
        <p className="lead mt-5 max-w-[52ch]">Track scans, manage detection rules and see where alerts come from.</p>
        <WorkspacePreview />
      </section>

      <div className="border-t border-line">
        <Split
          id="engine"
          title={
            <>
              Behind the <em>engine</em>
            </>
          }
          lead="A scan moves through a queue, a set of checks and a report. Each part has its own job, so one slow step does not hold up the rest."
          aside={
            <Link href="/documentation/architecture" className="link">
              Explore the architecture
              <ArrowUpRight size={16} strokeWidth={1.75} />
            </Link>
          }
        >
          <Folds items={ENGINE.map(({ title, body }) => ({ title, body: <p>{body}</p> }))} />
        </Split>
      </div>

      <section className="overflow-hidden border-t border-line">
        <div className="wrap flex flex-wrap items-center justify-between gap-6 pt-20 lg:pt-24">
          <h2 className="title">
            Start your first <em>scan</em>
          </h2>
          <Link href="/signup" className="btn btn-main">
            Create an account
            <ArrowUpRight size={18} strokeWidth={1.75} />
          </Link>
        </div>
        <p aria-hidden className="word-dots mt-10 text-center">
          ThreatForge
        </p>
      </section>
    </>
  );
}
