import { render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import ResearchDatasetsPage from '@/app/(app)/(dashboard)/research/datasets/page';
import { getResearchDatasets } from '@/lib/api';

jest.mock('@/lib/api', () => ({
  getResearchDatasets: jest.fn(),
}));

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={queryClient}><ResearchDatasetsPage /></QueryClientProvider>);
}

describe('ResearchDatasetsPage', () => {
  it('renders dataset rows and hides absolute paths', async () => {
    (getResearchDatasets as jest.Mock).mockResolvedValue({
      datasets: [{
        dataset_id: 'cicids2017',
        name: 'CICIDS2017',
        priority: 'primary',
        task: 'network_anomaly_detection',
        status: 'source_verified',
        raw_path: 'C:\\datasets\\raw\\cicids2017',
        processed_path: 'datasets/processed/cicids2017',
        contains_malware_binaries: false,
        safe_to_handle_on_dev_machine: true,
        notes: 'Primary benchmark.',
      }],
    });
    renderPage();
    expect(await screen.findByText('CICIDS2017')).toBeInTheDocument();
    expect(screen.getByText('hidden')).toBeInTheDocument();
    expect(screen.queryByText(/C:\\datasets/)).not.toBeInTheDocument();
  });
});
