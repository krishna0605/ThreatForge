import type { Metadata } from 'next';
import Link from 'next/link';
import AccountPanel from '@/components/site/account/AccountPanel';
import LoginForm from '@/components/site/account/LoginForm';

export const metadata: Metadata = { title: 'Log in', description: 'Log in to your ThreatForge workspace.' };

export default function LoginPage() {
  return (
    <AccountPanel
      title="Log in"
      lead="Open your ThreatForge workspace."
      footer={
        <>
          New here?{' '}
          <Link href="/signup" className="link">
            Create an account
          </Link>
        </>
      }
    >
      <LoginForm />
    </AccountPanel>
  );
}
