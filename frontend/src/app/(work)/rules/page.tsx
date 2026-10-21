import type { Metadata } from 'next';
import Rules from '@/components/work/Rules';

export const metadata: Metadata = { title: 'Rules' };

export default function RulesPage() {
  return <Rules />;
}
