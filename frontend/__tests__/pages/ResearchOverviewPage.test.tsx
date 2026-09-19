import { render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import ResearchOverviewPage from '@/app/(app)/(dashboard)/research/page';
import { getResearchOverview } from '@/lib/api';

jest.mock('@/lib/api', () => ({
  getResearchOverview: jest.fn(),
}));

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={queryClient}><ResearchOverviewPage /></QueryClientProvider>);
}

describe('ResearchOverviewPage', () => {
  it('renders title, questions, counts, and pending state', async () => {
    (getResearchOverview as jest.Mock).mockResolvedValue({
      title: 'ThreatForge Research',
      primary_task: 'network_anomaly_detection',
      summary: 'Explainable cybersecurity research.',
      research_questions: ['Can explanations help analysts?'],
      counts: { datasets: 6, experiments: 0, models: 0, sample_outputs: 0 },
      latest_experiment: null,
      artifact_status: {
        datasets_documented: true,
        experiments_indexed: false,
        results_available: false,
        explanations_available: false,
        error_analysis_available: false,
      },
    });
    renderPage();
    expect(await screen.findByText('ThreatForge Research')).toBeInTheDocument();
    expect(screen.getByText('Can explanations help analysts?')).toBeInTheDocument();
    expect(screen.getByText('Experiment artifacts are not indexed yet')).toBeInTheDocument();
  });
});
