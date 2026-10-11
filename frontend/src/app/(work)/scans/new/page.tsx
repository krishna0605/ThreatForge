import type { Metadata } from 'next';
import NewScan from '@/components/work/NewScan';

export const metadata: Metadata = { title: 'New scan' };

export default function NewScanPage() {
  return <NewScan />;
}
