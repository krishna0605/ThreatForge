import type { Metadata } from 'next';
import Profile from '@/components/work/settings/Profile';

export const metadata: Metadata = { title: 'Settings' };

export default function ProfilePage() {
  return <Profile />;
}
