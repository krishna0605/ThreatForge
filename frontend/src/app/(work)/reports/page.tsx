import type { Metadata } from 'next';
import { Suspense } from 'react';
import Library from '@/components/work/Library';

export const metadata: Metadata = { title: 'Reports' };

export default function ReportsPage() {
  return (
    <Suspense>
      <Library reports />
    </Suspense>
  );
}
