import registry from '../../../hf-ml-service/app/ml/models/model_registry.json';
import { exactly, latestResults, modelName, percent, reasonName, SCANNER_MODELS, startOf, type Measured } from '@/lib/research';

const measured = (model_name: string, f1: number | null, run_id = 'run') => ({ model_name, f1, run_id, dataset_id: 'ember' }) as Measured;

it('keeps the newest result of each model, best first', () => {
  const rows = latestResults([
    measured('a', 0.99, 'x_20260601T100000Z'),
    measured('a', 0.5, 'x_20260602T100000Z'),
    measured('b', 0.9),
    measured('c', null),
    // Two names for one method
    measured('xgboost_classifier', 0.7),
    measured('malware_xgboost_baseline', 0.6),
  ]);
  expect(rows.map(({ model_name, f1 }) => `${model_name} ${f1}`)).toEqual(['b 0.9', 'xgboost_classifier 0.7', 'a 0.5', 'c null']);
});

it.each([[0.99817, '99.8%'], [1, '100%'], [0.901, '90%'], [0.0007, '0.1%'], [0.0001, '0%'], [0, '0%'], [null, '']])(
  'never rounds %s up to a perfect result',
  (value, text) => expect(percent(value)).toBe(text),
);

it('reads the start of a run from its name', () => {
  expect(startOf('network_xgboost_cicids2017_20260608T165149227451Z')).toBe('2026-06-08T16:51:49Z');
  expect(startOf('local')).toBe('');
});

it('names models and reasons in words', () => {
  expect(reasonName('bwd_packet_length_std')).toBe('Reply packet length spread');
  expect([modelName('xgboost_classifier'), modelName('decision_tree'), modelName(null)]).toEqual(['XGBoost', 'Decision tree', 'Unknown model']);
});

it('shows the numbers that were measured for the scanner', () => {
  const { programs, pictures, connections } = registry.models;
  const measuredOnce = {
    programs: [programs.metrics.with_these_limits.suspicious.found, programs.metrics.with_these_limits.suspicious.false_alarms, programs.metrics.judged_on],
    pictures: [pictures.metrics.with_these_limits.suspicious.found_from_20_percent, pictures.metrics.with_these_limits.suspicious.false_alarms, pictures.metrics.judged_on],
    connections: [connections.metrics.with_these_limits.suspicious['SSH-Patator'], connections.metrics.with_these_limits.suspicious.false_alarms, connections.metrics.judged_on],
  };
  expect(Object.keys(registry.models).sort()).toEqual(SCANNER_MODELS.map(({ key }) => key).sort());
  for (const { key, found, falseAlarms, judged } of SCANNER_MODELS) {
    const [first, second, count] = measuredOnce[key as keyof typeof measuredOnce];
    expect([found, falseAlarms]).toEqual([first, second]);
    expect(judged).toContain(count.toLocaleString('en'));
  }
});

it.each([[0.933, '93.3%'], [0.0097, '0.97%'], [0.0188, '1.9%'], [1, 'over 99.9%'], [0.9952, '99.5%']])('writes %s with the digits that matter', (value, text) => expect(exactly(value)).toBe(text));
