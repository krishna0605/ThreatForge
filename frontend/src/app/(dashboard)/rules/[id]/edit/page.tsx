import { redirect } from 'next/navigation';

export default async function RuleEditRedirect({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  redirect(`/rules/${id}`);
}
