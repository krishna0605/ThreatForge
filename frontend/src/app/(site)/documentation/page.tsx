import type { Metadata } from 'next';
import TopicPage from '@/components/site/docs/TopicPage';
import { TOPICS } from '@/components/site/docs/topics';

export const metadata: Metadata = {
  title: 'Documentation',
  description: TOPICS[0].lead,
};

export default function DocumentationPage() {
  return <TopicPage topic={TOPICS[0]} />;
}
