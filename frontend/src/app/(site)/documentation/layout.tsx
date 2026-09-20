import DocsBar from '@/components/site/docs/DocsBar';
import { SEARCH_INDEX, TOPICS } from '@/components/site/docs/topics';

export default function DocumentationLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <DocsBar topics={TOPICS.map(({ slug, title }) => ({ slug, title }))} index={SEARCH_INDEX} />
      {children}
    </>
  );
}
