import type { Metadata } from 'next';
import { notFound, permanentRedirect } from 'next/navigation';
import TopicPage from '@/components/site/docs/TopicPage';
import { TOPICS } from '@/components/site/docs/topics';

type Props = { params: Promise<{ topic: string }> };

const find = async (params: Props['params']) => {
  const { topic } = await params;
  return TOPICS.find(({ slug }) => slug === topic);
};

export const generateStaticParams = () => TOPICS.slice(1).map(({ slug }) => ({ topic: slug }));

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const topic = await find(params);
  return topic ? { title: `${topic.title}, documentation`, description: topic.lead } : {};
}

export default async function DocumentationTopicPage({ params }: Props) {
  const topic = await find(params);
  if (!topic) notFound();
  if (topic === TOPICS[0]) permanentRedirect('/documentation');
  return <TopicPage topic={topic} />;
}
