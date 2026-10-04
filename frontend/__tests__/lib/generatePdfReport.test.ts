const mockTextCalls: string[] = [];
const mockAutoTableCalls: Array<{ head?: unknown; body?: unknown }> = [];
const mockSave = jest.fn();

jest.mock('jspdf', () => {
  return jest.fn().mockImplementation(() => ({
    internal: {
      pageSize: {
        getWidth: () => 210,
        getHeight: () => 297,
      },
    },
    GState: jest.fn(),
    saveGraphicsState: jest.fn(),
    restoreGraphicsState: jest.fn(),
    setTextColor: jest.fn(),
    setFontSize: jest.fn(),
    setFont: jest.fn(),
    setGState: jest.fn(),
    text: jest.fn((value: string | string[]) => {
      if (Array.isArray(value)) {
        mockTextCalls.push(value.join(' '));
      } else {
        mockTextCalls.push(value);
      }
    }),
    setFillColor: jest.fn(),
    setDrawColor: jest.fn(),
    setLineWidth: jest.fn(),
    rect: jest.fn(),
    roundedRect: jest.fn(),
    triangle: jest.fn(),
    line: jest.fn(),
    addPage: jest.fn(),
    setPage: jest.fn(),
    getNumberOfPages: jest.fn(() => 5),
    splitTextToSize: jest.fn((text: string) => [text]),
    save: mockSave,
  }));
});

jest.mock('jspdf-autotable', () => ({
  __esModule: true,
  default: jest.fn((doc: { lastAutoTable?: { finalY: number } }, options: { head?: unknown; body?: unknown }) => {
    mockAutoTableCalls.push({ head: options.head, body: options.body });
    doc.lastAutoTable = { finalY: 80 };
  }),
}));

describe('generatePdfReport', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockTextCalls.length = 0;
    mockAutoTableCalls.length = 0;
  });

  it('renders research evidence, top features, rules, analyst summary, MITRE, and limitations', async () => {
    const { generatePdfReport } = await import('@/lib/generatePdfReport');

    generatePdfReport({
      id: 'scan-123456789',
      status: 'completed',
      scan_type: 'full',
      total_files: 1,
      threats_found: 1,
      duration_seconds: 3,
      created_at: '2026-06-08T10:00:00Z',
      completed_at: '2026-06-08T10:00:03Z',
      options: {},
      files: [
        {
          filename: 'sample.exe',
          file_hash_sha256: 'abc123',
          mime_type: 'application/x-msdownload',
          file_size: 2048,
          entropy: 7.8,
        },
      ],
      findings: [
        {
          id: 'finding-1',
          finding_type: 'malware',
          severity: 'high',
          title: 'ML Detection: Suspicious',
          description: 'Model marked the sample suspicious.',
          confidence: 0.88,
          remediation: 'Review in a controlled environment.',
        },
      ],
      research_evidence: {
        enabled: true,
        source: 'indexed_research_artifact',
        task: 'malware_feature_classification',
        dataset_id: 'ember',
        model_name: 'xgboost_classifier',
        model_stage: 'phase_6_improved',
        prediction: 1,
        prediction_label: 'suspicious',
        risk_score: 0.91,
        confidence: 0.88,
        top_features: [
          {
            feature: 'entropy',
            value: 7.8,
            impact: 0.31,
            direction: 'increases_risk',
            method: 'shap',
          },
        ],
        rule_matches: [
          {
            rule_name: 'SuspiciousPowerShell',
            severity: 'high',
            matched_evidence: ['powershell'],
            category: 'yara',
          },
        ],
        analyst_explanation: 'The sample was marked suspicious because entropy increased the risk score.',
        recommended_action: 'Review static indicators in a controlled analysis environment.',
        mitre_attack: [
          {
            technique_id: 'T1059',
            technique_name: 'Command and Scripting Interpreter',
            tactic: 'Execution',
            source: 'rule_or_finding_text',
          },
        ],
        limitations: ['This explanation is decision-support evidence, not proof of malicious activity.'],
        artifact_references: ['experiments/runs/run-1/explanations/explanation_summary.json'],
      },
    });

    const renderedText = mockTextCalls.join(' ');
    const tableText = JSON.stringify(mockAutoTableCalls);

    expect(renderedText).toContain('RESEARCH EVIDENCE AND EXPLANATION');
    expect(renderedText).toContain('ANALYST EXPLANATION');
    expect(renderedText).toContain('RECOMMENDED ACTION');
    expect(renderedText).toContain('Limitations and Safety Notice');
    expect(tableText).toContain('entropy');
    expect(tableText).toContain('SuspiciousPowerShell');
    expect(tableText).toContain('T1059');
    expect(tableText).toContain('experiments/runs/run-1/explanations/explanation_summary.json');
    expect(renderedText.toLowerCase()).not.toContain('confirmed malware');
    expect(renderedText.toLowerCase()).not.toContain('guaranteed attack');
    expect(mockSave).toHaveBeenCalledWith(expect.stringContaining('ThreatForge_Report_sample.exe'));
  });

  it('shows the stored result and never calls a check that did not run clean', async () => {
    const { generatePdfReport } = await import('@/lib/generatePdfReport');
    const scan = {
      id: 'scan-555555555', status: 'completed', scan_type: 'full', total_files: 1, threats_found: 0,
      duration_seconds: 2, created_at: '2026-06-08T10:00:00Z', completed_at: '2026-06-08T10:00:02Z',
      files: [{ filename: 'tool.exe', file_hash_sha256: 'abc', mime_type: 'application/x-dosexec', file_size: 10, entropy: 5 }],
      findings: [],
    };

    generatePdfReport({
      ...scan, score: 0, verdict: 'incomplete',
      checks: [
        { id: 'rules', name: 'Detection rules', state: 'clear', reason: '3 rules checked.' },
        { id: 'malware', name: 'Malware model', state: 'failed', reason: 'The service could not be reached.' },
      ],
    });
    expect(mockTextCalls.join(' ')).toContain('INCOMPLETE');
    expect(mockTextCalls.join(' ')).toContain('Could not run. The service could not be reached.');
    expect(JSON.stringify(mockAutoTableCalls)).toContain('Could not run');
    expect(mockTextCalls.join(' ')).not.toContain('[OK]');

    mockTextCalls.length = 0;
    generatePdfReport(scan);
    expect(mockTextCalls.join(' ')).toContain('NOT RATED');
    expect(mockTextCalls.join(' ')).not.toContain('CLEAN');
  });

  it('renders an unavailable research evidence section without failing', async () => {
    const { generatePdfReport } = await import('@/lib/generatePdfReport');

    generatePdfReport({
      id: 'scan-987654321',
      status: 'completed',
      scan_type: 'full',
      total_files: 1,
      threats_found: 0,
      duration_seconds: 2,
      created_at: '2026-06-08T10:00:00Z',
      completed_at: '2026-06-08T10:00:02Z',
      options: {},
      files: [
        {
          filename: 'clean.txt',
          file_hash_sha256: 'def456',
          mime_type: 'text/plain',
          file_size: 1024,
          entropy: 3.2,
        },
      ],
      findings: [],
      research_evidence: {
        enabled: false,
        source: 'unavailable',
        limitations: ['Research explanation artifacts are not available for this scan.'],
      },
    });

    const renderedText = mockTextCalls.join(' ');
    expect(renderedText).toContain('Research evidence unavailable');
    expect(renderedText).toContain('Limitations and Safety Notice');
    expect(mockSave).toHaveBeenCalledWith(expect.stringContaining('ThreatForge_Report_clean.txt'));
  });
});
