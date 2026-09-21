import type { Metadata } from 'next';
import Link from 'next/link';
import AccountPanel from '@/components/site/account/AccountPanel';
import SignupForm from '@/components/site/account/SignupForm';

export const metadata: Metadata = { title: 'Create an account', description: 'Create a free ThreatForge account.' };

export default function SignupPage() {
  return (
    <AccountPanel
      title="Create an account"
      lead="Free to use. You can start scanning right away."
      footer={
        <>
          Already have an account?{' '}
          <Link href="/login" className="link">
            Log in
          </Link>
        </>
      }
    >
      <SignupForm />
    </AccountPanel>
  );
}
