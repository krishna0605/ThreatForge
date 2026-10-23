import type { Metadata } from 'next';
import Mistakes from '@/components/work/research/Mistakes';

export const metadata: Metadata = { title: 'Mistakes of the models' };

export default function MistakesPage() {
  return <Mistakes />;
}
