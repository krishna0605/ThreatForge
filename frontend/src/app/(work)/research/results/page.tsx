import type { Metadata } from 'next';
import Results from '@/components/work/research/Results';

export const metadata: Metadata = { title: 'Research results' };

export default function ResultsPage() {
  return <Results />;
}
