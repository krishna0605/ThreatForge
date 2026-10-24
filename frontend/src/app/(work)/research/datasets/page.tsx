import type { Metadata } from 'next';
import { Datasets } from '@/components/work/research/Lists';

export const metadata: Metadata = { title: 'Datasets' };

export default function DatasetsPage() {
  return <Datasets />;
}
