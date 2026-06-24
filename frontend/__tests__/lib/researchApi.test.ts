describe('research API helpers', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    (window.localStorage.getItem as jest.Mock).mockReturnValue('token');
  });

  it('calls overview through the backend proxy', async () => {
    const { getResearchOverview } = await import('@/lib/api');
    (global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, status: 200, json: () => Promise.resolve({ title: 'Research' }) });
    await getResearchOverview();
    expect((global.fetch as jest.Mock).mock.calls[0][0]).toContain('/api/proxy/research/overview');
  });

  it('serializes dataset filters', async () => {
    const { getResearchDatasets } = await import('@/lib/api');
    (global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, status: 200, json: () => Promise.resolve({ datasets: [] }) });
    await getResearchDatasets({ task: 'network_anomaly_detection', priority: 'primary' });
    const url = (global.fetch as jest.Mock).mock.calls[0][0] as string;
    expect(url).toContain('/api/proxy/research/datasets?');
    expect(url).toContain('task=network_anomaly_detection');
    expect(url).toContain('priority=primary');
  });

  it('encodes explainability sample ids', async () => {
    const { getResearchExplainability } = await import('@/lib/api');
    (global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, status: 200, json: () => Promise.resolve({ sample_id: 'test/1' }) });
    await getResearchExplainability('test/1', { model: 'xgboost_classifier' });
    const url = (global.fetch as jest.Mock).mock.calls[0][0] as string;
    expect(url).toContain('/api/proxy/research/explainability/test%2F1');
    expect(url).toContain('model=xgboost_classifier');
  });
});
