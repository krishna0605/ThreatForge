import type { Metadata } from 'next';
import ReportPage from '@/components/work/ReportPage';

export const metadata: Metadata = { title: 'Report' };

export default async function OneReportPage({ params }: { params: Promise<{ id: string }> }) {
  return <ReportPage id={(await params).id} />;
}
