import type { Metadata } from 'next';
import RulePage from '@/components/work/RulePage';

export const metadata: Metadata = { title: 'Rule' };

export default async function OneRulePage({ params }: { params: Promise<{ id: string }> }) {
  return <RulePage id={(await params).id} />;
}
