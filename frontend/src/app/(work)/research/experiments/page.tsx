import type { Metadata } from 'next';
import { Experiments } from '@/components/work/research/Lists';

export const metadata: Metadata = { title: 'Experiments' };

export default function ExperimentsPage() {
  return <Experiments />;
}
