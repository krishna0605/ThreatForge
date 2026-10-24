import type { Metadata } from 'next';
import { Suspense } from 'react';
import { NewRule } from '@/components/work/RulePage';

export const metadata: Metadata = { title: 'New rule' };

export default function NewRulePage() {
  return (
    <Suspense>
      <NewRule />
    </Suspense>
  );
}
