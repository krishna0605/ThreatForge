import Link from 'next/link';
import { ArrowLeft, ArrowRight, BookOpen } from 'lucide-react';
import { USER_GUIDE } from '../SiteFooter';
import { TOPICS, type Topic } from './topics';

const address = (slug: string) => (slug === 'overview' ? '/documentation' : `/documentation/${slug}`);

export default function TopicPage({ topic }: { topic: Topic }) {
  const at = TOPICS.indexOf(topic);
  const previous = TOPICS[at - 1];
  const next = TOPICS[at + 1];

  return (
    <div className="wrap grid gap-x-16 pt-10 pb-20 lg:grid-cols-[minmax(0,1fr)_200px] lg:pt-14 lg:pb-28">
      <article className="min-w-0">
        <h1 className="title">{topic.title}</h1>
        <p className="lead mt-5 max-w-[60ch]">{topic.lead}</p>
        {topic.sections.map(({ id, title, body }) => (
          <section key={id} id={id} className="mt-12 lg:mt-14">
            <h2 className="mb-4 text-2xl font-[550] tracking-[-0.02em]">{title}</h2>
            <div className="[&>ol]:max-w-[68ch] [&>p]:max-w-[68ch] [&>ol.dots]:max-w-none">{body}</div>
          </section>
        ))}

        <nav aria-label="More documentation" className="mt-16 grid gap-3 border-t border-line pt-8 sm:grid-cols-2">
          {previous && (
            <Link href={address(previous.slug)} className="panel flex items-center gap-3 p-4 font-medium text-ink hover:border-accent hover:text-accent">
              <ArrowLeft size={18} strokeWidth={1.75} />
              {previous.title}
            </Link>
          )}
          {next && (
            <Link
              href={address(next.slug)}
              className="panel flex items-center justify-end gap-3 p-4 font-medium text-ink hover:border-accent hover:text-accent sm:col-start-2"
            >
              {next.title}
              <ArrowRight size={18} strokeWidth={1.75} />
            </Link>
          )}
        </nav>
      </article>

      <aside className="hidden lg:block">
        <div className="sticky top-28 text-[0.9375rem]">
          <h2 className="mb-3 font-medium">On this page</h2>
          <ul className="space-y-2">
            {topic.sections.map(({ id, title }) => (
              <li key={id}>
                <a href={`#${id}`} className="hover:text-accent">
                  {title}
                </a>
              </li>
            ))}
          </ul>
          <a href={USER_GUIDE} target="_blank" rel="noopener" className="link mt-6 border-t border-line pt-6">
            <BookOpen size={16} strokeWidth={1.75} />
            Open the user guide
          </a>
        </div>
      </aside>
    </div>
  );
}
