import type { Metadata } from 'next';
import SharedReport from '@/components/result/SharedReport';

export const metadata: Metadata = { title: 'Shared report', robots: { index: false, follow: false } };

export default async function SharedReportPage({ params }: { params: Promise<{ token: string }> }) {
  return <SharedReport token={(await params).token} />;
}
