import type { Metadata } from 'next';
import Explanations from '@/components/work/research/Explanations';

export const metadata: Metadata = { title: 'Explanations' };

export default function ExplanationsPage() {
  return <Explanations />;
}
