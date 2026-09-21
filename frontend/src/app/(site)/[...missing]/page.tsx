import type { Metadata } from 'next';
import { notFound } from 'next/navigation';

export const metadata: Metadata = { title: 'Page not found' };

/** Sends every unknown address to the 404 page in this layout. */
export default function MissingPage() {
  notFound();
}
