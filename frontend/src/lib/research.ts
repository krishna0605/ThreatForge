/** The model experiments behind ThreatForge: public data, runs and measured results. */
import { useQuery } from '@tanstack/react-query';
import { apiGet } from './api';

export interface Dataset {
  dataset_id: string;
  name: string;
  priority: string;
  task: string;
  source_url: string | null;
  notes: string | null;
}

export interface Run {
  id: string;
  experiment_id: string;
  run_id: string;
  task: string;
  dataset_id: string;
  seed: number | null;
  created_at: string;
}

export interface Measured {
  run_id: string | null;
  model_name: string;
  task: string;
  dataset_id: string;
  precision: number | null;
  recall: number | null;
  f1: number | null;
  false_positive_rate: number | null;
  latency_ms_per_sample: number | null;
}

export interface Reason {
  feature: string;
  value?: unknown;
  impact?: number | null;
  direction?: string;
}

export interface Sample {
  sample_id: string;
  model_name: string | null;
  dataset_id: string | null;
  prediction_label: string | null;
}

export interface Mistake extends Sample {
  /** How certain the model was of its wrong answer. */
  confidence: number | null;
}

export interface Explanation {
  sample_id: string;
  model: string | null;
  dataset_id: string | null;
  prediction_label: string | null;
  risk_score: number | null;
  top_features: Reason[];
}

export const SUBJECTS = [
  {
    task: 'network_anomaly_detection',
    name: 'Network attacks',
    about: 'Telling attacks apart from normal traffic in recorded connections',
    note: 'Training and test data come from the same recording, so expect lower numbers on another network.',
  },
  {
    task: 'malware_feature_classification',
    name: 'Malware',
    about: 'Recognizing malicious Windows programs by their structure, without running them',
    note: 'EMBER holds measurements of programs, not the programs themselves. Rules have nothing to read there, so the methods that rely on them find nothing.',
  },
  {
    task: 'steganography_detection',
    name: 'Hidden data',
    about: 'Finding pictures that carry hidden messages. So far tested only on simple pictures we made ourselves.',
    note: 'Several methods reach 100% because we made these pictures ourselves in one simple way. Real pictures are much harder.',
  },
];
export const subjectName = (task: string) => SUBJECTS.find((subject) => subject.task === task)?.name ?? words(task);

/** The models that rate files in a scan. The numbers are those of the registry in `hf-ml-service`. */
export const SCANNER_MODELS = [
  {
    key: 'programs',
    name: 'Windows programs',
    about: 'Learned from the structure of 513,586 real programs of 2018. Newer malware can look different, so expect to find less of it.',
    found: 0.933,
    falseAlarms: 0.0097,
    judged: '200,000 programs',
  },
  {
    key: 'pictures',
    name: 'Hidden data in pictures',
    about: 'Counts pictures where hidden data fills at least a fifth of the lowest bits. Shorter messages are missed more often.',
    found: 0.9952,
    falseAlarms: 0.0085,
    judged: '10,624 pictures',
  },
  {
    key: 'connections',
    name: 'Network attacks',
    about: 'Knows the attacks it learned very well. New kinds of password guessing are only noticed by counting, not by the model.',
    found: 1,
    falseAlarms: 0.0188,
    judged: '382,633 connections',
  },
];
/** A share with the digits that matter. Nothing is ever called perfect. */
export const exactly = (part: number) =>
  part >= 0.9995 ? 'over 99.9%' : `${(part * 100).toLocaleString('en', { maximumFractionDigits: part < 0.01 ? 2 : 1 })}%`;

const DATA: Record<string, { name: string; about: string }> = {
  cicids2017: { name: 'CICIDS2017', about: 'Five days of recorded office traffic with staged attacks. The scanner learned its network model from it.' },
  unsw_nb15: { name: 'UNSW-NB15', about: 'A second collection of traffic with nine kinds of attack, meant to confirm the network results.' },
  ember: { name: 'EMBER', about: 'Measurements of 800,000 Windows programs, half of them malware. It holds numbers only, no programs. The scanner learned from it.' },
  generated_lsb_stego: { name: 'Generated pictures', about: 'A small set we made ourselves with data hidden in the lowest bits. It checks the method and says little about real pictures.' },
  alaska2: { name: 'ALASKA2', about: 'Color photos made for research on hidden data. The scanner learned from 5,000 of them.' },
  bossbase: { name: 'BOSSBase', about: 'A classic set of 10,000 grey photos for research on hidden data. The scanner learned from them.' },
};
export const datasetName = (id: string | null) => (id ? (DATA[id]?.name ?? words(id)) : 'Unknown data');
export const datasetAbout = ({ dataset_id, notes }: Dataset) => DATA[dataset_id]?.about ?? notes ?? '';

const MODELS: Record<string, string> = {
  xgboost_classifier: 'XGBoost',
  lightgbm_classifier: 'LightGBM',
  mlp_classifier: 'Neural network',
  autoencoder_anomaly: 'Autoencoder',
  random_forest: 'Random forest',
  malware_random_forest: 'Random forest',
  histogram_random_forest: 'Random forest',
  malware_logistic_regression: 'Logistic regression',
  malware_xgboost_baseline: 'XGBoost',
  malware_lightgbm_baseline: 'LightGBM',
  hybrid_yara_ml_risk: 'Rules and model together',
  yara_only_baseline: 'Rules only',
  majority_classifier: 'Always answers "harmless"',
  stego_statistical_ensemble: 'Several statistics together',
  stego_small_cnn: 'Small image network',
  chi_square_heuristic_baseline: 'Chi-square test',
  lsb_heuristic_baseline: 'Lowest-bit test',
};
/** "decision_tree" as "Decision tree". */
export const words = (name: string) => name.charAt(0).toUpperCase() + name.slice(1).replaceAll('_', ' ');
export const modelName = (name: string | null) => (name ? (MODELS[name] ?? words(name)) : 'Unknown model');

const SHORT: Record<string, string> = {
  avg: 'average', bwd: 'reply', fwd: 'request', iat: 'time gap', init: 'initial', lsb: 'lowest bits',
  max: 'maximum', min: 'minimum', s: 'per second', seg: 'segment', std: 'spread', win: 'window',
};
/** "bwd_packet_length_std" as "Reply packet length spread". */
export const reasonName = (feature: string) => words(feature.split('_').map((part) => SHORT[part] ?? part).join('_'));

export function percent(part: number | null | undefined) {
  if (part === null || part === undefined) return '';
  const value = part * 100;
  // A result just below 100 must not look perfect.
  return `${(value > 99 && value < 100) || (value >= 0.05 && value < 1) ? value.toFixed(1) : Math.round(value)}%`;
}

/** The name of a run ends with the moment it started, for example 20260608T165149227451Z. */
export function startOf(run: string | null) {
  const [, year, month, day, hour, minute, second] = run?.match(/_(\d{4})(\d\d)(\d\d)T(\d\d)(\d\d)(\d\d)\d*Z$/) ?? [];
  return year ? `${year}-${month}-${day}T${hour}:${minute}:${second}Z` : '';
}

/** The newest result of every model on every dataset, best first. */
export function latestResults(rows: Measured[]) {
  const seen = new Set<string>();
  return rows
    .toSorted((a, b) => startOf(b.run_id).localeCompare(startOf(a.run_id)))
    .filter(({ dataset_id, model_name }) => {
      const key = `${dataset_id} ${modelName(model_name)}`;
      return !seen.has(key) && seen.add(key);
    })
    .toSorted((a, b) => (b.f1 ?? -1) - (a.f1 ?? -1));
}

const HOUR = 60 * 60_000;
export const useDatasets = () =>
  useQuery({ queryKey: ['research', 'datasets'], queryFn: () => apiGet<{ datasets: Dataset[] }>('/research/datasets').then(({ datasets }) => datasets), staleTime: HOUR });
export const useRuns = () =>
  useQuery({ queryKey: ['research', 'runs'], queryFn: () => apiGet<{ experiments: Run[] }>('/research/experiments?per_page=100').then(({ experiments }) => experiments), staleTime: HOUR });
export const useResults = () =>
  useQuery({ queryKey: ['research', 'results'], queryFn: () => apiGet<{ metrics: Measured[] }>('/research/results').then(({ metrics }) => metrics), staleTime: HOUR });
export const useMistakes = (kind: string) =>
  useQuery({
    queryKey: ['research', 'mistakes', kind],
    queryFn: () => apiGet<{ errors: Mistake[] }>(`/research/error-analysis?limit=100&error_type=${kind}`).then(({ errors }) => errors),
    staleTime: HOUR,
  });
export const useSamples = () =>
  useQuery({ queryKey: ['research', 'samples'], queryFn: () => apiGet<{ samples: Sample[] }>('/research/explainability').then(({ samples }) => samples), staleTime: HOUR });
export const useExplanation = (sample: string, model: string) =>
  useQuery({
    queryKey: ['research', 'explanation', sample, model],
    queryFn: () => apiGet<Explanation>(`/research/explainability/${encodeURIComponent(sample)}?${new URLSearchParams({ model })}`),
    enabled: !!sample,
    staleTime: HOUR,
  });
