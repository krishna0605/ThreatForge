import type { Metadata } from 'next';
import Link from 'next/link';
import AccountPanel from '@/components/site/account/AccountPanel';
import { ForgotForm } from '@/components/site/account/ResetForms';

export const metadata: Metadata = { title: 'Reset your password' };

export default function ForgotPasswordPage() {
  return (
    <AccountPanel
      title="Reset your password"
      lead="Enter the email you use for ThreatForge and we will send you a link."
      footer={
        <Link href="/login" className="link">
          Back to log in
        </Link>
      }
    >
      <ForgotForm />
    </AccountPanel>
  );
}
