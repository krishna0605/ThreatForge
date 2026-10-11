import type { Metadata } from 'next';
import AccountPanel from '@/components/site/account/AccountPanel';
import GoogleReturn from '@/components/site/account/GoogleReturn';

export const metadata: Metadata = { title: 'Signing in', robots: { index: false, follow: false } };

export default function CallbackPage() {
  return (
    <AccountPanel title="Signing you in" lead="Google has confirmed your account.">
      <GoogleReturn />
    </AccountPanel>
  );
}
