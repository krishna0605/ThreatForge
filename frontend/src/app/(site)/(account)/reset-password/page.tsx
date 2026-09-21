import type { Metadata } from 'next';
import AccountPanel from '@/components/site/account/AccountPanel';
import { NewPasswordForm } from '@/components/site/account/ResetForms';

export const metadata: Metadata = { title: 'Choose a new password', robots: { index: false }, referrer: 'no-referrer' };

export default function ResetPasswordPage() {
  return (
    <AccountPanel title="Choose a new password" lead="You will use it the next time you log in.">
      <NewPasswordForm />
    </AccountPanel>
  );
}
