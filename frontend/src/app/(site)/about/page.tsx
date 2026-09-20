import type { Metadata } from 'next';
import Link from 'next/link';
import { ArrowUpRight } from 'lucide-react';
import StoryArt from '@/components/site/artwork/StoryArt';
import Closing from '@/components/site/Closing';
import { Facts, Split, Timeline } from '@/components/site/Pieces';
import { STACK } from '@/components/site/docs/facts';

export const metadata: Metadata = {
  title: 'About us',
  description: 'ThreatForge was built by Krishna Kapoor to investigate suspicious files, images and network traffic in one place.',
};

const HISTORY = [
  {
    when: '2024',
    title: 'The first question',
    body: 'Could a student investigate a suspicious file without assembling a lab from scratch?',
  },
  {
    when: '2024',
    title: 'Three kinds of evidence',
    body: 'The first engine brought programs, images and network captures into one workflow.',
  },
  {
    when: '2025',
    title: 'Machine learning',
    body: 'Models added a second opinion next to the patterns found by YARA rules.',
  },
  {
    when: '2025',
    title: 'A shared workspace',
    body: 'A dashboard, two-factor sign-in and reports made it easier to follow an investigation from start to finish.',
  },
];

export default function AboutPage() {
  return (
    <>
      <section className="wrap grid items-center gap-y-8 py-12 lg:grid-cols-[1fr_1.05fr] lg:py-16">
        <div className="text-center lg:text-left">
          <h1 className="display">
            Behind <em className="block">ThreatForge</em>
          </h1>
          <p className="lead mx-auto mt-6 max-w-[42ch] lg:mx-0">
            Krishna Kapoor built ThreatForge to investigate suspicious programs, hidden data and unusual traffic in one
            place.
          </p>
        </div>
        <StoryArt kind="mark" className="mx-auto aspect-[660/550] w-full max-w-[600px]" />
      </section>

      <div className="border-t border-line">
        <Split
          title={
            <>
              Meet the <em>founder</em>
            </>
          }
          lead="One developer connects the website, the Python services and the research behind them."
        >
          <div className="panel flex flex-col gap-6 p-6 sm:flex-row sm:p-8">
            <span
              aria-hidden
              className="dots grid size-20 shrink-0 place-items-center rounded-2xl text-2xl font-[560] tracking-tight text-accent"
            >
              KK
            </span>
            <div>
              <h3 className="heading">Krishna Kapoor</h3>
              <p className="text-mute">Founder and lead developer</p>
              <p className="mt-4 max-w-[52ch]">
                Krishna works across React, Python, machine learning and cloud infrastructure, with a focus on helping
                people understand what a scanner actually found.
              </p>
            </div>
          </div>
        </Split>
      </div>

      <div className="border-y border-line bg-soft">
        <Split
          title={
            <>
              How it <em>started</em>
            </>
          }
          aside={
            <Link href="/vision" className="link">
              Our vision
              <ArrowUpRight size={16} strokeWidth={1.75} />
            </Link>
          }
        >
          <Timeline items={HISTORY} />
        </Split>
      </div>

      <Split
        title={
          <>
            Under the <em>hood</em>
          </>
        }
        aside={
          <Link href="/documentation/stack" className="link">
            Explore the stack
            <ArrowUpRight size={16} strokeWidth={1.75} />
          </Link>
        }
      >
        <Facts caption="Technology used in each part of ThreatForge" head={['Part', 'Technology']} rows={STACK} />
      </Split>

      <Closing />
    </>
  );
}
