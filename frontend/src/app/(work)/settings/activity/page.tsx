import type { Metadata } from 'next';
import Activity from '@/components/work/settings/Activity';

export const metadata: Metadata = { title: 'Activity' };

export default function ActivityPage() {
  return <Activity />;
}
