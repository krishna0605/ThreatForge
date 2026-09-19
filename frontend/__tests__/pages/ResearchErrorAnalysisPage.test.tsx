import { render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import ResearchErrorAnalysisPage from '@/app/(app)/(dashboard)/research/error-analysis/page';
import { getResearchErrorAnalysis } from '@/lib/api';

jest.mock('@/lib/api', () => ({
  getResearchErrorAnalysis: jest.fn(),
}));

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={queryClient}><ResearchErrorAnalysisPage /></QueryClientProvider>);
}

describe('ResearchErrorAnalysisPage', () => {
  it('renders summary counts and error rows', async () => {
    (getResearchErrorAnalysis as jest.Mock).mockResolvedValue({
      summary: {
        false_positive_count: 1,
        false_negative_count: 2,
        high_confidence_error_count: 3,
        case_study_count: 4,
      },
      errors: [{
        sample_id: 'test-000002',
        error_type: 'false_positive',
        true_label: 0,
        prediction_label: 'attack',
        confidence: 0.95,
        risk_score: 0.95,
        top_features: [{ feature: 'packet_rate' }],
      }],
      threshold_tradeoffs: [],
      limitations: [],
    });
    renderPage();
    expect(await screen.findByText('test-000002')).toBeInTheDocument();
    expect(screen.getByText('packet_rate')).toBeInTheDocument();
    expect(screen.getByText('False Positives')).toBeInTheDocument();
  });
});
