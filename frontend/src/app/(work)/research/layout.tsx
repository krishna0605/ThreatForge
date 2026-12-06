import { Suspense } from 'react';
import ResearchPages from '@/components/work/research/ResearchPages';
import { PageTitle } from '@/components/work/States';

export default function ResearchLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <PageTitle title="Research" note="How well the models recognize threats, measured on test data" />
      <ResearchPages>
        <Suspense>{children}</Suspense>
      </ResearchPages>
    </>
  );
}
