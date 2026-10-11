import type { Metadata } from 'next';
import { Suspense } from 'react';
import Library from '@/components/work/Library';

export const metadata: Metadata = { title: 'Scans' };

export default function ScansPage() {
  return (
    <Suspense>
      <Library />
    </Suspense>
  );
}
