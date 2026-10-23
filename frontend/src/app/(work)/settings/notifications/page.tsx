import type { Metadata } from 'next';
import Notifications from '@/components/work/settings/Notifications';

export const metadata: Metadata = { title: 'Notifications' };

export default function NotificationsPage() {
  return <Notifications />;
}
