# Results

## Status

Phase 14 promotes selected local research artifacts into report-ready figures, tables, and summaries. The values below are observed on the configured local benchmark splits. They are not production-security claims, and they should be reviewed before being copied into the final report.

Generated run folders remain under `experiments/runs/` and are ignored by Git. Phase 14 promotes only small, reviewable CSV/PNG/JSON summaries into `paper/`, `docs/`, and `research/artifacts/`.

Expanded result interpretation boundaries are maintained in `LIMITATIONS.md`. If there is any conflict between a metric table and the limitation guidance, the limitation guidance controls the final report wording.

## Selected Runs

| Track | Run ID | Model | Role |
|---|---|---|---|
| Network baseline | `network_baselines_cicids2017_20260608T162505159861Z` | `random_forest` | Primary Phase 5 baseline reference. |
| Network improved | `network_xgboost_cicids2017_20260608T165149227451Z` | `xgboost_classifier` | Primary reviewed Phase 6/9 improved run. |
| Malware secondary | `malware_hybrid_yara_ml_ember_20260608T163050636573Z` | `hybrid_yara_ml_risk` | Secondary EMBER feature-vector prototype. |
| Steganography secondary | `stego_statistical_ensemble_generated_lsb_20260608T163153108174Z` | `stego_statistical_ensemble` | Secondary generated/statistical LSB prototype. |

## Dataset Summary

ThreatForge’s primary report target is CICIDS2017 network anomaly detection. UNSW-NB15, EMBER, ALASKA2, BOSSBase, and generated LSB stego are documented in the dataset governance layer, but Phase 14’s selected headline artifacts focus on the CICIDS2017 XGBoost run.

The report-ready dataset table is generated from `datasets/dataset_manifest.json` into `paper/tables/table_01_dataset_summary.csv`.

## Network Baseline Results

The selected network baseline reference is the Phase 5 random forest run on the processed CICIDS2017 split.

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC | Notes |
|---|---:|---:|---:|---:|---:|---:|---|
| `random_forest` | 0.9987 | 0.9966 | 0.9953 | 0.9960 | 0.9998 | 0.9981 | Observed on the selected CICIDS2017 benchmark split. |

## Network Improved Model Results

The selected improved model is XGBoost on the same primary CICIDS2017 research track.

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC | Notes |
|---|---:|---:|---:|---:|---:|---:|---|
| `xgboost_classifier` | 0.9991 | 0.9965 | 0.9982 | 0.9973 | 1.0000 | 0.9999 | Observed on the selected CICIDS2017 benchmark split. |

## Baseline vs Improved Comparison

On the selected local split, XGBoost slightly improves recall and F1 compared with the selected random-forest baseline, while precision is very similar. This should be described as a benchmark observation, not as evidence of general real-world detection superiority.

The report-ready comparison table is promoted to `paper/tables/table_02_model_comparison.csv`.

## Malware Secondary Results

The selected malware run uses EMBER-style feature vectors and a hybrid YARA plus ML risk formula. It is a secondary prototype track, not the primary thesis result.

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC | Notes |
|---|---:|---:|---:|---:|---:|---:|---|
| `hybrid_yara_ml_risk` | 0.5729 | 0.0000 | 0.0000 | 0.0000 | 0.9794 | 0.9769 | Threshold behavior needs review before any detection claim. |

The malware result should be framed as evidence that the pipeline can evaluate safe feature/metadata workflows, not as final malware-detection performance.

## Steganography Secondary Results

The selected steganography run uses generated/statistical LSB features and is also a secondary prototype track.

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC | Notes |
|---|---:|---:|---:|---:|---:|---:|---|
| `stego_statistical_ensemble` | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | Observed on a tiny controlled generated/statistical dataset. |

This result should not be generalized to ALASKA2, BOSSBase, or real image steganalysis without additional experiments.

## Latency Summary

Latency is recorded in generated run metrics and Phase 8 analysis tables. Phase 14 promotes table outputs rather than rewriting every raw latency row in this document. Final report language should state the measured environment and selected run ID when discussing latency.

## Error Analysis Summary

Phase 8 analysis outputs include false-positive rows, false-negative rows, high-confidence errors, threshold tradeoffs, case studies, and SOC-style metrics for the selected network run.

Promoted report-ready tables:

- `paper/tables/table_04_error_summary.csv`
- `paper/tables/table_05_threshold_tradeoffs.csv`
- `paper/tables/table_06_case_studies.csv`

## Explainability Summary

Phase 7 explanation artifacts exist for selected network, malware, and stego runs. The selected network figure is the XGBoost global feature-importance plot promoted to `paper/figures/fig_06_feature_importance_xgboost.png`.

Explanations are decision-support evidence. They indicate which features or rule-like signals influenced a model output; they are not proof that a sample or flow is malicious.

## Figures and Tables

Phase 14 promoted the following report-ready artifact groups:

- Figure manifest: `paper/figures/README.md`
- Table manifest: `paper/tables/README.md`
- Artifact inventory: `research/artifacts/artifact_inventory.csv`
- Machine-readable summary: `research/artifacts/results_summary.json`

Architecture and research pipeline diagram sources live under `docs/diagrams/`. UI and PDF screenshots remain pending capture until a real indexed UI state or safe mocked report state is available.

## Interpretation Boundaries

- Say "observed on this split," not "detects attacks generally."
- Say "benchmark result," not "production performance."
- Say "decision-support explanation," not "proof."
- Do not claim the system is ready for production security use.
- Do not claim it detects all malware, all attacks, or all steganography.
- Clearly label malware and steganography as secondary/prototype tracks.

## Remaining Result Gaps

- Mermaid PNG exports for architecture and pipeline diagrams require Mermaid CLI or manual rendering.
- Research dashboard and PDF report screenshots must be captured from real UI states; they are intentionally not fabricated.
- Malware threshold behavior needs review before any final performance statement.
- Steganography results need larger real-image experiments before any claim beyond generated/statistical LSB examples.
