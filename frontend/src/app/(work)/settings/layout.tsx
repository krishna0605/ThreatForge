import SettingsNav from '@/components/work/settings/SettingsNav';
import { PageTitle } from '@/components/work/States';

export default function SettingsLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <PageTitle title="Settings" note="Your account, and how ThreatForge works for you" />
      <SettingsNav />
      <div className="panel sheet">{children}</div>
    </>
  );
}
