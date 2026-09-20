import type { Metadata } from 'next';
import Link from 'next/link';
import { ArrowUpRight } from 'lucide-react';
import StoryArt from '@/components/site/artwork/StoryArt';
import Closing from '@/components/site/Closing';
import { Folds, Split, Timeline } from '@/components/site/Pieces';

export const metadata: Metadata = {
  title: 'Vision',
  description: 'Why ThreatForge exists, the principles behind it and the research that comes next.',
};

const PRINCIPLES = [
  {
    title: 'Explain the prediction',
    body: 'A model score is shown with the patterns that led to it. You should be able to question a result and trace it back to the evidence.',
  },
  {
    title: 'Show progress early',
    body: 'You can see when a scan starts, what is still waiting and when the report is ready. Nothing runs out of sight.',
  },
  {
    title: 'Limit access',
    body: 'Every request is checked against the person making it. Someone you share one report with sees that report and nothing else.',
  },
  {
    title: 'Keep the parts independent',
    body: 'The website, the scan queue and the models run separately, so a slow prediction does not interrupt someone reading a report.',
  },
];

const DIRECTION = [
  { when: 'Today', title: 'Three kinds of scan', body: 'Check files, images and network captures, and read the findings in one report.' },
  { when: 'Research', title: 'Isolated analysis', body: 'Run a suspicious file inside a sealed sandbox and record what it tries to do.' },
  { when: 'Research', title: 'Related signals', body: 'Look for small findings across many scans that point to one larger incident.' },
  { when: 'Idea', title: 'Coordinated response', body: 'Send a reviewed finding straight to the tools a team already uses to respond.' },
];

const VALUES = [
  {
    title: 'Openness and collaboration',
    body: 'The code and the benchmark results are public. A report holds the same evidence for everyone who opens it, so two reviewers can compare notes.',
  },
  {
    title: 'Privacy',
    body: 'Uploaded files are deleted once the scan ends. The findings stay with your account until you delete them.',
  },
  {
    title: 'Accessibility',
    body: 'Pages work with a keyboard, in light and dark themes, and in words a first-time analyst can follow.',
  },
  {
    title: 'Efficiency',
    body: 'A new model has to beat a simple baseline before it is used, and small models are preferred when they do the job.',
  },
];

const fold = ({ title, body }: { title: string; body: string }) => ({ title, body: <p>{body}</p> });

export default function VisionPage() {
  return (
    <>
      <section className="overflow-hidden">
        <div className="wrap pt-16 text-center lg:pt-24">
          <h1 className="display">
            Security tools <em className="block">for everyone</em>
          </h1>
          <p className="lead mx-auto mt-6 max-w-[48ch]">
            A small team should be able to investigate a suspicious file as thoroughly as a large security department.
          </p>
        </div>
        <StoryArt kind="wave" className="h-[320px] sm:h-[420px] lg:h-[480px]" />
      </section>

      <Split
        title={
          <>
            What guides <em>us</em>
          </>
        }
        lead="The goal is to put the evidence behind a prediction within reach of anyone reviewing it."
      >
        <Folds items={PRINCIPLES.map(fold)} />
      </Split>

      <div className="border-y border-line bg-soft">
        <Split
          title={
            <>
              Where we’re <em>going</em>
            </>
          }
          aside={
            <Link href="/documentation/roadmap" className="link">
              Research directions
              <ArrowUpRight size={16} strokeWidth={1.75} />
            </Link>
          }
        >
          <Timeline items={DIRECTION} />
        </Split>
      </div>

      <Split
        title={
          <>
            Values in <em>practice</em>
          </>
        }
        aside={
          <Link href="/about" className="link">
            About us
            <ArrowUpRight size={16} strokeWidth={1.75} />
          </Link>
        }
      >
        <Folds items={VALUES.map(fold)} />
      </Split>

      <Closing />
    </>
  );
}
