import { Suspense } from 'react';
import ResearchNav from '@/components/work/research/ResearchNav';
import { PageTitle } from '@/components/work/States';

export default function ResearchLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <PageTitle title="Research" note="How well different models recognize threats, measured on test data" />
      <ResearchNav />
      <div className="panel overflow-hidden">
        <Suspense>{children}</Suspense>
      </div>
    </>
  );
}
