export const queryKeys = {
  dashboardSummary: ['dashboard', 'summary'] as const,
  unreadCount: ['notifications', 'unread-count'] as const,
  notifications: (page = 1, perPage = 20) => ['notifications', page, perPage] as const,
  scans: (page = 1, status = '', order = 'desc') => ['scans', page, status, order] as const,
  scan: (id: string) => ['scan', id] as const,
  reports: (page = 1, search = '', threat = 'all', date = 'all') =>
    ['reports', page, search, threat, date] as const,
  report: (id: string) => ['report', id] as const,
  rules: (category = '', severity = '') => ['rules', category, severity] as const,
  rule: (id: string) => ['rule', id] as const,
  researchOverview: ['research', 'overview'] as const,
  researchDatasets: (task = '', priority = '', status = '') =>
    ['research', 'datasets', task, priority, status] as const,
  researchExperiments: (page = 1, datasetId = '', task = '', model = '', stage = '', status = '') =>
    ['research', 'experiments', page, datasetId, task, model, stage, status] as const,
  researchExperiment: (id: string) => ['research', 'experiment', id] as const,
  researchResults: (datasetId = '', task = '', model = '', stage = '') =>
    ['research', 'results', datasetId, task, model, stage] as const,
  researchExplainability: (sampleId = '', runId = '', model = '') =>
    ['research', 'explainability', sampleId, runId, model] as const,
  researchErrorAnalysis: (runId = '', model = '', errorType = '', limit = 25) =>
    ['research', 'error-analysis', runId, model, errorType, limit] as const,
  securityPreferences: ['settings', 'security-preferences'] as const,
  securitySessions: ['settings', 'security-sessions'] as const,
  ipWhitelist: ['settings', 'ip-whitelist'] as const,
  notificationPreferences: ['settings', 'notification-preferences'] as const,
};
