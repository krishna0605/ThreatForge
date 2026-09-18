'use client';

import { useAuth } from '@/lib/AuthContext';
import { motion } from 'framer-motion';
import dynamic from 'next/dynamic';
import { useQuery } from '@tanstack/react-query';
import {
  getDashboardSummary,
  getThreatMapData,
  getThreatOrigins,
} from '@/lib/api';
import { queryKeys } from '@/lib/queryKeys';

import {
  SystemHealthWidget,
  SeverityBreakdownWidget,
  RecentScansWidget,
  SecurityActionsWidget,
  ThreatOriginsWidget,
} from '@/components/dashboard';

interface HealthData {
  network_integrity: { value: number; label: string; subtitle: string };
  ai_confidence: { value: number; label: string; subtitle: string };
  firewall_status: { value: number; label: string; subtitle: string };
}

interface ScanItem {
  id: string;
  filename?: string;
  threats_found: number;
  status: string;
  created_at: string;
  scan_type: string;
  duration_seconds: number | null;
}

interface DashboardStats {
  total_scans: number;
  threats_found: number;
  clean_files: number;
  critical_alerts: number;
  storage?: string;
  network_integrity?: { value: number; label: string; subtitle: string };
  ai_confidence?: { value: number; label: string; subtitle: string };
  firewall_status?: { value: number; label: string; subtitle: string };
  [key: string]: unknown;
}

interface ActivityResponse {
  labels: string[];
  data: number[];
}

interface DistributionResponse {
  labels: string[];
  data: number[];
}

interface SeverityResponse {
// eslint-disable-next-line @typescript-eslint/no-explicit-any
    breakdown: any[];
}
interface ActionsResponse {
// eslint-disable-next-line @typescript-eslint/no-explicit-any
    actions: any[];
}
interface MapResponse {
// eslint-disable-next-line @typescript-eslint/no-explicit-any
    locations: any[];
}
interface OriginsResponse {
// eslint-disable-next-line @typescript-eslint/no-explicit-any
    origins: any[];
}

interface ActivityData {
  labels: string[];
  datasets: {
    label: string;
    data: number[];
    borderColor: string;
    backgroundColor: string;
    tension: number;
    fill: boolean;
    pointBackgroundColor: string;
    pointBorderColor: string;
    pointRadius: number;
    pointHoverRadius: number;
  }[];
}

interface DistributionData {
  labels: string[];
  datasets: {
    data: number[];
    backgroundColor: string[];
    borderColor: string;
    borderWidth: number;
  }[];
}

const ThreatDistributionWidget = dynamic(() => import('@/components/dashboard/ThreatDistributionWidget'), {
  ssr: false,
  loading: () => <div className="h-[220px] bg-gray-100 dark:bg-gray-800/50 rounded-sm animate-pulse" />
});

const ScanActivityWidget = dynamic(() => import('@/components/dashboard/ScanActivityWidget'), {
  ssr: false,
  loading: () => <div className="h-[220px] bg-gray-100 dark:bg-gray-800/50 rounded-sm animate-pulse" />
});

const ThreatMapWidget = dynamic(() => import('@/components/dashboard/ThreatMapWidget'), {
  ssr: false,
  loading: () => <div className="h-[220px] bg-gray-100 dark:bg-gray-800/50 rounded-sm animate-pulse" />
});

export default function DashboardPage() {
  const { user } = useAuth();
  const { data: summary, isLoading } = useQuery({
    queryKey: queryKeys.dashboardSummary,
    queryFn: getDashboardSummary,
    enabled: !!user,
    staleTime: 20_000,
  });
  const { data: mapData } = useQuery({
    queryKey: ['threats', 'map'],
    queryFn: getThreatMapData,
    enabled: !!user && !!summary,
    staleTime: 60_000,
  });
  const { data: originsData } = useQuery({
    queryKey: ['threats', 'origins'],
    queryFn: getThreatOrigins,
    enabled: !!user && !!summary,
    staleTime: 60_000,
  });

  const summaryData = summary as {
    stats?: DashboardStats;
    activity?: ActivityResponse;
    threat_distribution?: DistributionResponse;
    recent_scans?: ScanItem[];
    security_health?: HealthData;
    severity_breakdown?: SeverityResponse;
    security_actions?: ActionsResponse;
  } | undefined;

  const stats = summaryData?.stats || { total_scans: 0, threats_found: 0, clean_files: 0, critical_alerts: 0 };
  const recentScans = summaryData?.recent_scans || [];
  const healthData = summaryData?.security_health || null;
  const severityData = summaryData?.severity_breakdown?.breakdown || [];
  const securityActions = summaryData?.security_actions?.actions || [];
  const activityVal = summaryData?.activity;
  const distVal = summaryData?.threat_distribution;
  const activityData: ActivityData | null = activityVal ? {
    labels: activityVal.labels,
    datasets: [{
      label: 'Scans',
      data: activityVal.data,
      borderColor: '#008f39',
      backgroundColor: 'rgba(0,143,57,0.08)',
      tension: 0.4,
      fill: true,
      pointBackgroundColor: '#008f39',
      pointBorderColor: '#fff',
      pointRadius: 4,
      pointHoverRadius: 6,
    }],
  } : null;
  const distributionData: DistributionData | null = distVal ? {
    labels: distVal.labels,
    datasets: [{
      data: distVal.data,
      backgroundColor: ['#ef4444', '#f59e0b', '#22c55e', '#8b5cf6'],
      borderColor: '#ffffff',
      borderWidth: 2,
    }],
  } : null;
  const threatMapLocations = ((mapData as MapResponse | undefined)?.locations || []).map((l) => ({
    ...l,
    risk: String(l.risk)
  }));
  const threatOrigins = (originsData as OriginsResponse | undefined)?.origins || [];

  const now = new Date();
  const month = now.toLocaleString('default', { month: 'short' });
  const year = now.getFullYear();

  const statCards = [
    { label: 'Total Scans', value: stats.total_scans, icon: 'search', color: 'text-blue-500', bg: 'bg-blue-500/10 border-blue-500/20' },
    { label: 'Threats Found', value: stats.threats_found, icon: 'bug_report', color: 'text-red-500', bg: 'bg-red-500/10 border-red-500/20' },
    { label: 'Clean Files', value: stats.clean_files, icon: 'check_circle', color: 'text-green-500', bg: 'bg-green-500/10 border-green-500/20' },
    { label: 'Critical Alerts', value: stats.critical_alerts, icon: 'warning', color: 'text-yellow-500', bg: 'bg-yellow-500/10 border-yellow-500/20' },
  ];

  if (isLoading) {
    return (
      <div className="flex items-center justify-center min-h-[60vh]">
        <div className="flex flex-col items-center gap-3">
          <motion.span
            animate={{ rotate: 360 }}
            transition={{ repeat: Infinity, duration: 1.5, ease: 'linear' }}
            className="material-icons text-primary text-4xl"
            aria-hidden="true"
          >
            sync
          </motion.span>
          <span className="font-mono text-xs text-text-muted dark:text-gray-500 tracking-wider">LOADING_DASHBOARD...</span>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Welcome Header */}
      <div className="flex items-start justify-between">
        <div>
          <h2 className="font-display text-2xl md:text-3xl font-bold text-text-main dark:text-white">
            Welcome back, <span className="text-primary">{user?.display_name || 'User'}</span>
          </h2>
          <div className="flex items-center gap-2 mt-1">
            <span className="w-1.5 h-1.5 bg-green-500 rounded-full animate-pulse" />
            <span className="font-mono text-[10px] text-text-muted dark:text-gray-500 uppercase tracking-wider">SYSTEM_STATUS: ONLINE</span>
          </div>
        </div>
        <span className="font-mono text-xs text-text-muted dark:text-gray-500 tracking-wider">
          {month} {year}
        </span>
      </div>

      {/* Stat Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {statCards.map((s, i) => (
          <motion.div
            key={i}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.08, type: 'spring', stiffness: 120, damping: 16 }}
            whileHover={{ y: -3, boxShadow: '0 8px 25px rgba(0,0,0,0.06)' }}
            className={`glass-panel border p-5 flex items-center gap-4 cursor-default ${s.bg}`}
          >
            <div className={`p-2.5 rounded-sm ${s.bg}`}>
              <span className={`material-symbols-outlined text-2xl ${s.color}`} aria-hidden="true">{s.icon}</span>
            </div>
            <div>
              <p className="font-mono text-[10px] text-text-muted dark:text-gray-500 uppercase tracking-wider mb-1">{s.label}</p>
              <p className="font-display text-3xl font-bold text-text-main dark:text-white leading-none">{s.value}</p>
            </div>
          </motion.div>
        ))}
      </div>

      {/* System Security Health */}
      <SystemHealthWidget data={healthData} />

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <ThreatDistributionWidget data={distributionData} />
        <ScanActivityWidget data={activityData} />
      </div>

      {/* Severity + Recent Scans Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <SeverityBreakdownWidget data={severityData.length > 0 ? severityData : null} />
        <RecentScansWidget scans={recentScans} />
      </div>

      {/* Recommended Security Actions */}
      <SecurityActionsWidget actions={securityActions} />

      {/* Global Threat Map + Top Origins */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <ThreatMapWidget locations={threatMapLocations} />
        <ThreatOriginsWidget origins={threatOrigins} />
      </div>
    </div>
  );
}
