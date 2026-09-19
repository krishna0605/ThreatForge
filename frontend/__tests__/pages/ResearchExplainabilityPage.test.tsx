import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import ResearchExplainabilityPage from '@/app/(app)/(dashboard)/research/explainability/page';
import { getResearchExplainability } from '@/lib/api';

jest.mock('@/lib/api', () => ({
  getResearchExplainability: jest.fn(),
}));

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={queryClient}><ResearchExplainabilityPage /></QueryClientProvider>);
}

describe('ResearchExplainabilityPage', () => {
  it('validates sample id before fetching and renders explanation evidence', async () => {
    const user = userEvent.setup();
    (getResearchExplainability as jest.Mock).mockResolvedValue({
      sample_id: 'test-000001',
      model: 'xgboost_classifier',
      dataset_id: 'cicids2017',
      prediction_label: 'suspicious',
      confidence: 0.91,
      risk_score: 0.91,
      top_features: [{ feature: 'flow_duration', value: 123, impact: 0.2, direction: 'increases_risk' }],
      rule_matches: [],
      analyst_explanation: 'Flow duration increased risk.',
      recommended_action: 'Review flow context.',
      limitations: ['Not proof.'],
    });
    renderPage();
    expect(screen.getByText('No explanation loaded')).toBeInTheDocument();
    expect(getResearchExplainability).not.toHaveBeenCalled();

    await user.type(screen.getByLabelText('Sample ID'), 'test-000001');
    await user.click(screen.getByText('Load'));

    expect(await screen.findByText('flow_duration')).toBeInTheDocument();
    expect(getResearchExplainability).toHaveBeenCalledWith('test-000001', { run_id: '', model: '' });
  });
});
