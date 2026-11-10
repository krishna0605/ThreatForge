import type { Metadata } from 'next';
import { BookOpen } from 'lucide-react';
import Chapters from '@/components/site/docs/map/Chapters';
import PageSearch from '@/components/site/docs/map/PageSearch';
import SystemMap from '@/components/site/docs/map/SystemMap';
import { PARTS, ROADMAP, START, VIEW_NAMES } from '@/components/site/docs/map/parts';
import type { Section } from '@/components/site/docs/topics';
import { USER_GUIDE } from '@/components/site/SiteFooter';

const LEAD = 'Six parts work on every scan, from the upload to the report.';
export const metadata: Metadata = { title: 'Documentation', description: LEAD };

const Sections = ({ items }: { items: Section[] }) =>
  items.map(({ id, title, body }) => (
    <section key={id} id={id} className="mt-12">
      <h3 className="heading mb-4">{title}</h3>
      <div className="[&>ol]:max-w-[68ch] [&>p]:max-w-[68ch]">{body}</div>
    </section>
  ));

const List = ({ id, title, items }: { id: string; title: string; items: [string, string][] }) => (
  <section id={id}>
    <h3 className="heading mb-4">{title}</h3>
    <dl className="border-t border-line">
      {items.map(([term, text]) => (
        <div key={term} className="border-b border-line py-3">
          <dt className="font-medium text-ink">{term}</dt>
          <dd className="text-[0.9375rem] leading-6">{text}</dd>
        </div>
      ))}
    </dl>
  </section>
);

export default function DocumentationPage() {
  return (
    <>
      <div className="wrap pt-10 lg:pt-12">
        <div className="flex flex-col gap-6 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h1 className="title">
              How ThreatForge <em>works</em>
            </h1>
            <p className="lead mt-3">{LEAD}</p>
          </div>
          <PageSearch />
        </div>
        <SystemMap />
      </div>

      <div className="wrap grid gap-x-16 pt-24 pb-24 lg:grid-cols-[180px_minmax(0,1fr)] lg:pt-28 lg:pb-32">
        <Chapters />
        <div className="min-w-0 space-y-24">
          <article id="start">
            <h2 className="title">Start here</h2>
            <p className="mt-5">
              <a href={USER_GUIDE} target="_blank" rel="noopener" className="link">
                <BookOpen size={16} strokeWidth={1.75} />
                Open the user guide
              </a>
            </p>
            <Sections items={START} />
          </article>
          {PARTS.map(({ id, name, purpose, stack, security, more }) => (
            <article key={id} id={id}>
              <h2 className="title">{name}</h2>
              <p className="lead mt-5 max-w-[60ch]">{purpose.join(' ')}</p>
              <div className="mt-10 grid gap-x-12 gap-y-10 md:grid-cols-2">
                <List id={`${id}-stack`} title={VIEW_NAMES.stack} items={stack} />
                <List id={`${id}-security`} title={VIEW_NAMES.security} items={security} />
              </div>
              <Sections items={more} />
            </article>
          ))}
          <article id="roadmap">
            <h2 className="title">{ROADMAP.title}</h2>
            <p className="lead mt-5 max-w-[60ch]">{ROADMAP.lead}</p>
            <Sections items={ROADMAP.sections} />
          </article>
        </div>
      </div>
    </>
  );
}
