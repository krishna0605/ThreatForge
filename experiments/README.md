# Experiments Directory

This directory is reserved for reproducible research experiments.

Planned structure:

```text
experiments/
├── configs/
├── runs/
├── metrics/
├── plots/
├── tables/
└── model_cards/
```

Phase 5 adds the first research experiment config and runner for CICIDS2017 network baseline models. The runnable code lives in `ml-service/experiments/`; this top-level folder stores trackable configs and ignored generated artifacts.

Generated run artifacts should normally remain uncommitted unless intentionally selected for the final report.

## Phase 5 Network Baselines

Trackable config:

```text
experiments/configs/network_baselines_cicids2017.json
```

Run from `ml-service/` after Phase 4 preprocessing:

```bash
python -m experiments.cli run --config ../experiments/configs/network_baselines_cicids2017.json
python -m experiments.cli summarize --run-dir ../experiments/runs/<run_id>
python -m experiments.cli compare --metrics-dir ../experiments/metrics
```

The baseline experiment trains:

- Majority classifier.
- Logistic Regression.
- Decision Tree.
- Random Forest.
- Isolation Forest.

Outputs are written under `experiments/runs/<run_id>/` and are ignored by Git. Do not commit generated parquet files, model binaries, metrics, plots, or run directories unless a later reporting phase deliberately promotes a small final artifact.

A metrics-only copy is also written under `experiments/metrics/<run_id>/metrics.json` for comparison commands.

## Phase 6 XGBoost Improved Models

Trackable configs:

```text
experiments/configs/network_xgboost_cicids2017.json
experiments/configs/malware_xgboost_ember.json
experiments/configs/stego_xgboost_generated_lsb.json
```

Run from `ml-service/` after the matching Phase 4 processed splits exist:

```bash
python -m experiments.cli run --config ../experiments/configs/network_xgboost_cicids2017.json
python -m experiments.cli run --config ../experiments/configs/malware_xgboost_ember.json
python -m experiments.cli run --config ../experiments/configs/stego_xgboost_generated_lsb.json
python -m experiments.cli compare --metrics-dir ../experiments/metrics
```

The improved-model configs use `xgboost_classifier` only. They do not add LightGBM, neural networks, SHAP, LIME, or dashboard/API changes.

## Completed Phase 5 and 6 Model Matrix

Additional configs:

```text
experiments/configs/malware_baselines_ember.json
experiments/configs/stego_baselines_generated_lsb.json
experiments/configs/network_lightgbm_cicids2017.json
experiments/configs/network_mlp_cicids2017.json
experiments/configs/network_autoencoder_cicids2017.json
experiments/configs/malware_lightgbm_ember.json
experiments/configs/malware_hybrid_yara_ml_ember.json
experiments/configs/stego_statistical_ensemble_generated_lsb.json
experiments/configs/stego_small_cnn_generated_lsb.json
```

All configs use the same experiment CLI and write ignored run artifacts under `experiments/runs/<run_id>/` plus metrics copies under `experiments/metrics/<run_id>/`.

Malware experiments use safe feature vectors or metadata only. Steganography CNN experiments require preprocessed `pixel_*` tensor-style columns and do not download image datasets automatically.

## Phase 7 Explainability

Phase 7 explains completed experiment runs without retraining models:

```bash
python -m experiments.cli explain --run-dir ../experiments/runs/<run_id> --model xgboost_classifier --sample-count 20
```

The command reads the saved config, metrics, model artifact, predictions, and processed test split. It writes ignored artifacts under:

```text
experiments/runs/<run_id>/explanations/
├── explanation_summary.json
├── explanation_quality.json
├── samples/
└── plots/
```

Supported explanation paths include SHAP for tree/boosted tabular models, coefficient explanations for linear models, LIME for model-agnostic local explanations, reconstruction-error contribution for autoencoders, and rule/statistical evidence for malware and steganography models.

These artifacts are research evidence. They should not be presented as ground truth or final results until generated from real processed datasets and manually reviewed.

## Phase 8 Evaluation and Error Analysis

Phase 8 analyzes a completed run/model:

```bash
python -m experiments.cli analyze --run-dir ../experiments/runs/<run_id> --model xgboost_classifier
```

Optional controls:

```bash
--top-k-errors 25
--threshold-step 0.05
--high-confidence-threshold 0.90
--top-k-case-studies 10
```

The command writes ignored artifacts under:

```text
experiments/runs/<run_id>/analysis/<model>/
├── analysis_summary.json
├── tables/
└── plots/
```

Generated analysis includes binary metrics, multiclass metrics when `target_multiclass` exists, SOC-style alert metrics, threshold tradeoffs, false positives, false negatives, high-confidence errors, case studies, and research plots.

Missing explanations are not fatal; the analysis records that explanation-linked evidence is unavailable.

## Phase 9 Reproducibility Wrapper

Phase 9 adds a repo-root wrapper for reviewer-friendly runs:

```bash
python experiments/run_experiment.py --config experiments/configs/network_xgboost_cicids2017.json --model xgboost_classifier --explain --analyze
```

The wrapper reuses the internal ML-service CLI:

- `python -m experiments.cli run`
- `python -m experiments.cli explain`
- `python -m experiments.cli analyze`

It then writes reproducibility metadata into the ignored run directory:

```text
experiments/runs/<run_id>/
├── reproducibility_manifest.json
├── environment_snapshot.json
├── command_log.txt
├── notes.md
└── model_cards/
```

Use `--dry-run` to validate config and processed split availability without training.
