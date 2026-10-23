import type { Metadata } from 'next';
import Security from '@/components/work/settings/Security';

export const metadata: Metadata = { title: 'Security' };

export default function SecurityPage() {
  return <Security />;
}
