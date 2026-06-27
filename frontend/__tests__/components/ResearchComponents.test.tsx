import { render, screen } from '@testing-library/react';
import {
  DatasetCard,
  ErrorAnalysisTable,
  ExplanationPanel,
  ResearchStatusStrip,
  ResultsTable,
} from '@/components/research';

describe('Research components', () => {
  it('renders status strip pending and available states', () => {
    render(<ResearchStatusStrip status={{ datasets_documented: true, experiments_indexed: false }} />);
    expect(screen.getByText('Datasets')).toBeInTheDocument();
    expect(screen.getByText('AVAILABLE')).toBeInTheDocument();
    expect(screen.getAllByText('PENDING').length).toBeGreaterThan(0);
  });

  it('renders dataset metadata without absolute paths', () => {
    render(<DatasetCard dataset={{
      dataset_id: 'cicids2017',
      name: 'CICIDS2017',
      priority: 'primary',
      task: 'network_anomaly_detection',
      status: 'source_verified',
      raw_path: 'C:\\Users\\ADMIN\\datasets\\raw',
      processed_path: 'datasets/processed/cicids2017',
      contains_malware_binaries: false,
      safe_to_handle_on_dev_machine: true,
      notes: 'Primary benchmark.',
    }} />);
    expect(screen.getByText('CICIDS2017')).toBeInTheDocument();
    expect(screen.getByText('hidden')).toBeInTheDocument();
    expect(screen.queryByText(/C:\\Users/)).not.toBeInTheDocument();
  });

  it('renders null metrics safely', () => {
    render(<ResultsTable rows={[{
      model_name: 'xgboost_classifier',
      run_id: 'run_1',
      f1: 0.8,
      roc_auc: null,
    }]} />);
    expect(screen.getByText('xgboost_classifier')).toBeInTheDocument();
    expect(screen.getByText('0.800')).toBeInTheDocument();
  });

  it('renders explanation evidence', () => {
    render(<ExplanationPanel explanation={{
      sample_id: 'test-000001',
      model: 'xgboost_classifier',
      prediction_label: 'suspicious',
      confidence: 0.91,
      risk_score: 0.91,
      top_features: [{ feature: 'flow_duration', value: 123, impact: 0.2, direction: 'increases_risk' }],
      rule_matches: [],
      analyst_explanation: 'Flow duration increased model risk.',
      recommended_action: 'Review flow context.',
      limitations: ['Not proof of malicious activity.'],
    }} />);
    expect(screen.getByText('suspicious')).toBeInTheDocument();
    expect(screen.getByText('flow_duration')).toBeInTheDocument();
    expect(screen.getByText('Review flow context.')).toBeInTheDocument();
  });

  it('renders error rows', () => {
    render(<ErrorAnalysisTable errors={[{
      sample_id: 'test-000002',
      error_type: 'false_positive',
      true_label: 0,
      prediction_label: 'attack',
      confidence: 0.95,
      risk_score: 0.95,
      top_features: [{ feature: 'packet_rate' }],
    }]} />);
    expect(screen.getByText('test-000002')).toBeInTheDocument();
    expect(screen.getByText('false_positive')).toBeInTheDocument();
    expect(screen.getByText('packet_rate')).toBeInTheDocument();
  });
});
