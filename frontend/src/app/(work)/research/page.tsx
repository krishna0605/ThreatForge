import type { Metadata } from 'next';
import Overview from '@/components/work/research/Overview';

export const metadata: Metadata = { title: 'Research' };

export default function ResearchPage() {
  return <Overview />;
}
