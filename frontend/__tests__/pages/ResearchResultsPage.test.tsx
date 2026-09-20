import { render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import ResearchResultsPage from '@/app/(app)/(dashboard)/research/results/page';
import { getResearchResults } from '@/lib/api';

jest.mock('@/lib/api', () => ({
  getResearchResults: jest.fn(),
}));

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={queryClient}><ResearchResultsPage /></QueryClientProvider>);
}

describe('ResearchResultsPage', () => {
  it('renders metric table and null AUC values safely', async () => {
    (getResearchResults as jest.Mock).mockResolvedValue({
      filters: {},
      metrics: [{
        model_name: 'random_forest',
        run_id: 'run_1',
        accuracy: 0.9,
        f1: 0.8,
        roc_auc: null,
        pr_auc: null,
      }],
      limitations: ['Generated locally.'],
    });
    renderPage();
    expect(await screen.findByText('random_forest')).toBeInTheDocument();
    expect(screen.getByText('0.900')).toBeInTheDocument();
    expect(screen.getByText('Generated locally.')).toBeInTheDocument();
  });
});
