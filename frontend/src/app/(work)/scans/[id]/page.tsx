import type { Metadata } from 'next';
import ScanPage from '@/components/work/ScanPage';

export const metadata: Metadata = { title: 'Scan result' };

export default async function OneScanPage({ params }: { params: Promise<{ id: string }> }) {
  return <ScanPage id={(await params).id} />;
}
