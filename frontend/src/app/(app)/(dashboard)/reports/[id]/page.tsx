'use client';

import { useState } from 'react';
import Link from 'next/link';
import { useParams } from 'next/navigation';
import { useQuery } from '@tanstack/react-query';
import { getReport } from '@/lib/api';
import { queryKeys } from '@/lib/queryKeys';
import type { ScanDetail } from '@/lib/generatePdfReport';
import { describeResult, toneText, type ScanCheck, type Verdict } from '@/lib/scanResult';

interface ReportFile {
  filename: string;
  file_size: number;
  file_hash_sha256?: string;
  mime_type?: string;
  entropy?: number;
}

interface ReportFinding {
  id: string;
  finding_type?: string;
  severity: string;
  title: string;
  description?: string;
  confidence?: number | null;
  remediation?: string;
  details?: Record<string, unknown>;
  rule_matches?: { rule_name: string; matched_strings: string[] }[];
}

interface ReportDetail {
  id: string;
  status: string;
  threats_found: number;
  score: number | null;
  verdict: Verdict | null;
  checks?: ScanCheck[];
  duration_seconds: number | null;
  created_at: string;
  completed_at?: string;
  scan_type?: string;
  total_files?: number;
  options?: Record<string, unknown>;
  files?: ReportFile[];
  findings?: ReportFinding[];
  research_evidence?: ScanDetail['research_evidence'];
}

export default function ReportDetailPage() {
  const params = useParams();
  const reportId = params.id as string;
  const [exporting, setExporting] = useState(false);
  const { data, isLoading, error } = useQuery({
    queryKey: queryKeys.report(reportId),
    queryFn: () => getReport(reportId),
  });
  const report = data as ReportDetail | undefined;
  const file = report?.files?.[0];
  const findings = report?.findings || [];

  if (isLoading) {
    return (
      <div className="flex items-center justify-center min-h-[50vh]">
        <span className="font-mono text-xs text-text-muted dark:text-gray-500">LOADING_REPORT...</span>
      </div>
    );
  }

  if (error || !report) {
    return (
      <div className="p-4 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-400 text-sm font-mono">
        {error instanceof Error ? error.message : 'Report not found'}
      </div>
    );
  }

  const result = describeResult(report);

  const handleExportPdf = async () => {
    setExporting(true);
    try {
      const { generatePdfReport } = await import('@/lib/generatePdfReport');
      generatePdfReport({
        id: report.id,
        status: report.status,
        scan_type: report.scan_type || 'full',
        total_files: report.total_files || report.files?.length || 1,
        threats_found: report.threats_found,
        duration_seconds: report.duration_seconds,
        score: report.score,
        verdict: report.verdict,
        checks: report.checks,
        created_at: report.created_at,
        completed_at: report.completed_at || report.created_at,
        options: report.options || {},
        files: (report.files || []).map(file => ({
          filename: file.filename,
          file_hash_sha256: file.file_hash_sha256 || '',
          mime_type: file.mime_type || 'unknown',
          file_size: file.file_size || 0,
          entropy: file.entropy || 0,
        })),
        findings: (report.findings || []).map(finding => ({
          id: finding.id,
          finding_type: finding.finding_type || 'malware',
          severity: finding.severity,
          title: finding.title,
          description: finding.description || '',
          confidence: finding.confidence,
          remediation: finding.remediation || '',
          details: finding.details,
          rule_matches: finding.rule_matches,
        })),
        research_evidence: report.research_evidence,
      });
    } catch (err) {
      console.error('PDF export failed:', err);
    } finally {
      setTimeout(() => setExporting(false), 1000);
    }
  };

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <Link href="/reports" className="text-xs font-mono text-primary no-underline hover:underline">
        ← Back to Reports
      </Link>

      <div className="glass-panel border border-gray-200 dark:border-gray-700 p-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h1 className="font-display text-2xl font-bold text-text-main dark:text-white">
              {file?.filename || 'Security Report'}
            </h1>
            <p className="font-mono text-[10px] text-text-muted dark:text-gray-500 mt-1">
              ID: {report.id} • Created: {new Date(report.created_at).toLocaleString()}
            </p>
          </div>
          <div className="flex items-start gap-4">
            <div className="text-right font-mono text-xs">
              <p className="text-primary font-bold">{report.confidence ?? 0}% CONFIDENCE</p>
              <p className={report.threats_found > 0 ? 'text-red-500' : 'text-green-500'}>
                {report.threats_found} threat(s)
              </p>
            </div>
            <button
              type="button"
              onClick={handleExportPdf}
              disabled={exporting}
              className="inline-flex items-center gap-2 rounded border border-primary/30 px-3 py-2 font-mono text-xs font-bold text-primary hover:bg-primary/10 disabled:opacity-60"
            >
              <span className="material-symbols-outlined text-sm">picture_as_pdf</span>
              {exporting ? 'EXPORTING...' : 'Export PDF'}
            </button>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {[
          { label: 'Status', value: report.status },
          { label: 'Duration', value: `${report.duration_seconds || 0}s` },
          { label: 'Findings', value: String(findings.length) },
        ].map((item) => (
          <div key={item.label} className="glass-panel border border-gray-200 dark:border-gray-700 p-4">
            <p className="text-[10px] font-mono text-text-muted dark:text-gray-500 uppercase tracking-wider">{item.label}</p>
            <p className="font-display text-xl font-bold text-text-main dark:text-white">{item.value}</p>
          </div>
        ))}
      </div>

      <div className="glass-panel border border-gray-200 dark:border-gray-700 overflow-hidden">
        <div className="px-5 py-3 border-b border-gray-200 dark:border-gray-700">
          <h2 className="font-display text-base font-bold text-text-main dark:text-white">Findings</h2>
        </div>
        {findings.length === 0 ? (
          <p className="p-6 text-sm font-mono text-text-muted dark:text-gray-500">No findings recorded for this report.</p>
        ) : (
          findings.map((finding) => (
            <div key={finding.id} className="px-5 py-4 border-b border-gray-100 dark:border-gray-800 last:border-0">
              <div className="flex items-center gap-2 mb-1">
                <span className="font-mono text-xs font-bold text-text-main dark:text-white">{finding.title}</span>
                <span className="font-mono text-[10px] uppercase text-primary">{finding.severity}</span>
              </div>
              {finding.description && (
                <p className="font-mono text-[11px] text-text-muted dark:text-gray-500">{finding.description}</p>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
