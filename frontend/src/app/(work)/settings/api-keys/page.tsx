import type { Metadata } from 'next';
import ApiKeys from '@/components/work/settings/ApiKeys';

export const metadata: Metadata = { title: 'API keys' };

export default function ApiKeysPage() {
  return <ApiKeys />;
}
