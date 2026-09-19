import { render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import ResearchExperimentsPage from '@/app/(app)/(dashboard)/research/experiments/page';
import { getResearchExperiments } from '@/lib/api';

jest.mock('@/lib/api', () => ({
  getResearchExperiments: jest.fn(),
}));

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={queryClient}><ResearchExperimentsPage /></QueryClientProvider>);
}

describe('ResearchExperimentsPage', () => {
  it('renders filters, pagination, and empty state', async () => {
    (getResearchExperiments as jest.Mock).mockResolvedValue({
      experiments: [],
      pagination: { page: 1, per_page: 20, total: 0, pages: 0 },
    });
    renderPage();
    expect(await screen.findByText('No indexed experiments')).toBeInTheDocument();
    expect(screen.getByLabelText('Dataset')).toBeInTheDocument();
    expect(screen.getByText(/0 runs/)).toBeInTheDocument();
  });
});
