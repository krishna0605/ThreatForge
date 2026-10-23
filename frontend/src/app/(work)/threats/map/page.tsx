import type { Metadata } from 'next';
import ThreatMap from '@/components/work/ThreatMap';

export const metadata: Metadata = { title: 'Threat map' };

export default function ThreatMapPage() {
  return <ThreatMap />;
}
