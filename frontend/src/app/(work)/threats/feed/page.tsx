import type { Metadata } from 'next';
import { Suspense } from 'react';
import ThreatFeed from '@/components/work/ThreatFeed';

export const metadata: Metadata = { title: 'Threat feed' };

export default function ThreatFeedPage() {
  return (
    <Suspense>
      <ThreatFeed />
    </Suspense>
  );
}
