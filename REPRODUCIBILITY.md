# Reproducibility Plan

## Status

The Phase 4-9 local research workflow has been executed. Processed splits exist for the required local research tracks, baseline and improved runs have been generated, selected explanations and error analysis artifacts exist, and the Phase 9 wrapper has produced reviewer-ready CICIDS2017 XGBoost runs. Results remain benchmark-specific and should not be described as production guarantees.

Reproduction commands do not download datasets automatically and should not publish generated artifacts without review. Responsible-use and limitation rules are maintained in `ETHICS_AND_SAFETY.md`, `LIMITATIONS.md`, and `research/safety/README.md`.

## Environment Overview

ThreatForge uses:

- Frontend: Next.js and React.
- Backend: Python and Flask.
- ML service: Python, FastAPI-style service, pandas, NumPy, scikit-learn, Pillow, and joblib.
- Storage and services: Supabase/PostgreSQL and Redis.
- Observability: Prometheus and Grafana.

Research-specific dependencies are added in stages. Phase 4 adds `pyarrow` for processed parquet files. Phase 5 adds `matplotlib` and `seaborn` for confusion-matrix plots. Phase 6 adds `xgboost`, `lightgbm`, and `torch` for improved model paths. Phase 7 adds `shap` and `lime` for offline research explanations.

## Planned Data Pipeline

```mermaid
flowchart TD
    A["Raw public dataset"] --> B["Loader"]
    B --> C["Validation"]
    C --> D["Preprocessing"]
    D --> E["Train/validation/test split"]
    E --> F["Processed dataset metadata"]
    E --> G["Experiment runner"]
```

## Phase 9 Reproducibility Runner

Phase 9 adds a repo-root wrapper around the existing ML-service experiment CLI:

```bash
python experiments/run_experiment.py --config experiments/configs/network_xgboost_cicids2017.json --model xgboost_classifier --explain --analyze
```

The wrapper validates processed split availability, runs the internal experiment CLI, optionally generates explanations and analysis, then writes reproducibility metadata.

Each reproducible run saves:

- Config file copy.
- Metrics JSON.
- Confusion matrix data.
- ROC and PR curve data.
- Predictions for error analysis.
- Model card.
- Notes and timestamp.
- Reproducibility manifest.
- Environment snapshot.
- Command log.

## Phase 5 Baseline Experiment Commands

Phase 5 adds a research experiment CLI inside `ml-service`. It reads the processed Phase 4 splits and writes ignored run artifacts.

From `ml-service/`:

```bash
python -m experiments.cli run --config ../experiments/configs/network_baselines_cicids2017.json
python -m experiments.cli summarize --run-dir ../experiments/runs/<run_id>
python -m experiments.cli compare --metrics-dir ../experiments/metrics
```

The baseline config trains and evaluates:

- Majority classifier.
- Logistic Regression.
- Decision Tree.
- Random Forest.
- Isolation Forest.

Expected generated outputs:

```text
experiments/runs/<run_id>/
├── config.json
├── run_metadata.json
├── metrics.json
├── predictions_test.parquet
├── models/
├── tables/
│   └── baseline_comparison.csv
└── plots/
```

The runner also writes a copy of each `metrics.json` under `experiments/metrics/<run_id>/` so the comparison command can scan metrics without loading full run artifacts. These files are generated research artifacts and remain ignored by Git unless a later report phase intentionally selects small final figures or tables.

## Phase 6 XGBoost Improved Model Commands

Phase 6 adds XGBoost improved-model configs for the three research modules. These commands require the matching Phase 4 processed splits to exist locally.

From `ml-service/`:

```bash
python -m experiments.cli run --config ../experiments/configs/network_xgboost_cicids2017.json
python -m experiments.cli run --config ../experiments/configs/malware_xgboost_ember.json
python -m experiments.cli run --config ../experiments/configs/stego_xgboost_generated_lsb.json
python -m experiments.cli compare --metrics-dir ../experiments/metrics
```

Primary expected real-data run:

- `network_xgboost_cicids2017.json` after CICIDS2017 has been downloaded and preprocessed.

Secondary runs:

- `malware_xgboost_ember.json` after EMBER feature-vector splits exist.
- `stego_xgboost_generated_lsb.json` after generated/statistical stego splits exist.

The completed Phase 6 implementation includes XGBoost, LightGBM, MLP, autoencoder anomaly detection, hybrid YARA plus ML risk scoring, stego statistical ensemble, and small-CNN gating. SHAP/LIME remain Phase 7 offline explanation methods, and app prediction behavior remains unchanged by default.

## Phase 5 and 6 Completion Commands

The remaining Phase 5 and Phase 6 models add malware baselines, steganography baselines, LightGBM, MLP, autoencoder, hybrid YARA plus ML risk scoring, and stego statistical/CNN paths.

After the matching Phase 4 processed splits exist, run from `ml-service/`:

```bash
python -m experiments.cli run --config ../experiments/configs/malware_baselines_ember.json
python -m experiments.cli run --config ../experiments/configs/stego_baselines_generated_lsb.json
python -m experiments.cli run --config ../experiments/configs/network_lightgbm_cicids2017.json
python -m experiments.cli run --config ../experiments/configs/network_mlp_cicids2017.json
python -m experiments.cli run --config ../experiments/configs/network_autoencoder_cicids2017.json
python -m experiments.cli run --config ../experiments/configs/malware_lightgbm_ember.json
python -m experiments.cli run --config ../experiments/configs/malware_hybrid_yara_ml_ember.json
python -m experiments.cli run --config ../experiments/configs/stego_statistical_ensemble_generated_lsb.json
python -m experiments.cli run --config ../experiments/configs/stego_small_cnn_generated_lsb.json
python -m experiments.cli compare --metrics-dir ../experiments/metrics
```

The small CNN path requires Phase 4 steganography tensor-style features named `pixel_*`. The generated LSB metadata now includes safe synthetic `pixel_*` features, so the `stego_small_cnn_generated_lsb` run completes locally.

## Current Reviewer-Ready Run

The latest PowerShell reproduction-script run is:

```text
experiments/runs/network_xgboost_cicids2017_20260608T165149227451Z/
```

It includes:

- `metrics.json`
- `predictions_test.parquet`
- `explanations/explanation_summary.json`
- `analysis/xgboost_classifier/analysis_summary.json`
- `reproducibility_manifest.json`
- `environment_snapshot.json`
- `command_log.txt`
- `notes.md`
- `model_cards/xgboost_classifier.md`

## Phase 7 Explainability Commands

Phase 7 explains completed Phase 5 or Phase 6 experiment runs. It does not retrain models and does not change the live `/predict` behavior.

From `ml-service/`, after a run directory exists:

```bash
python -m experiments.cli explain --run-dir ../experiments/runs/<run_id> --model xgboost_classifier --sample-count 20
```

Expected generated outputs:

```text
experiments/runs/<run_id>/
└── explanations/
    ├── explanation_summary.json
    ├── explanation_quality.json
    ├── samples/
    └── plots/
```

Explanation methods are selected deterministically by model type:

- Tree and boosted models use SHAP when available, with feature importance as fallback.
- Linear models use coefficients, with LIME as fallback.
- MLP models use LIME when possible.
- Autoencoder models use reconstruction-error contribution.
- Malware/rule models use safe rule and risk-component evidence.
- Steganography heuristic models use statistical signal explanations.

Generated explanation artifacts remain ignored by Git. Final case studies should only be copied into report files after real datasets have been downloaded, preprocessed, and reviewed.

## Phase 8 Evaluation and Error Analysis Commands

Phase 8 analyzes completed Phase 5 or Phase 6 experiment runs. It reads saved metrics, predictions, processed test splits, and optional Phase 7 explanations.

From `ml-service/`, after a run directory exists:

```bash
python -m experiments.cli analyze --run-dir ../experiments/runs/<run_id> --model xgboost_classifier
```

Optional analysis controls:

```bash
python -m experiments.cli analyze \
  --run-dir ../experiments/runs/<run_id> \
  --model xgboost_classifier \
  --top-k-errors 25 \
  --threshold-step 0.05 \
  --high-confidence-threshold 0.90 \
  --top-k-case-studies 10
```

Expected generated outputs:

```text
experiments/runs/<run_id>/analysis/<model>/
├── analysis_summary.json
├── tables/
└── plots/
```

The analysis command generates binary metrics, multiclass metrics when labels are present, SOC-style alert metrics, threshold tradeoffs, false-positive and false-negative tables, high-confidence error tables, case studies, and research plots. Missing explanations are non-fatal and are recorded as a limitation.

## Phase 9 Reproduce Scripts

Windows PowerShell:

```powershell
.\scripts\reproduce_network_results.ps1
```

Unix-like shell:

```bash
bash scripts/reproduce_network_results.sh
```

The scripts check for processed CICIDS2017 splits and run the Phase 9 wrapper:

```bash
python experiments/run_experiment.py --config experiments/configs/network_xgboost_cicids2017.json --model xgboost_classifier --explain --analyze
```

They do not download datasets or install dependencies. If processed splits are missing, they print the Phase 4 preprocessing command.

## Phase 11 ML-Service Research APIs

Phase 11 exposes generated research summaries through the ML-service without changing the reproducibility commands.

Run the ML-service after installing dependencies and setting `ML_API_KEY`, then query:

```bash
curl -H "X-API-Key: $ML_API_KEY" http://localhost:7860/research/metrics
curl -H "X-API-Key: $ML_API_KEY" http://localhost:7860/research/models
```

To generate explanations through the service for an existing run:

```bash
curl -X POST http://localhost:7860/research/explain \
  -H "X-API-Key: $ML_API_KEY" \
  -H "Content-Type: application/json" \
  -d "{\"run_dir\":\"experiments/runs/<run_id>\",\"model\":\"xgboost_classifier\",\"sample_count\":20,\"top_k\":5}"
```

The live prediction endpoint also supports opt-in research context:

```bash
curl -X POST "http://localhost:7860/predict?research_mode=true" \
  -H "X-API-Key: $ML_API_KEY" \
  -F "file=@sample.exe"
```

Default `/predict` behavior is unchanged. Research mode adds a lightweight explanation from runtime static indicators only; SHAP and LIME remain offline experiment-run explanation methods. The APIs read local generated summaries from `experiments/metrics/` and `experiments/runs/`, and they intentionally avoid exposing raw datasets, processed parquet files, packet captures, archives, image datasets, or model binaries.

## Phase 10 Backend Research API Indexing

Phase 10 indexes small generated research summaries into Supabase so future frontend research pages can load metadata without reading raw datasets, processed parquet files, model binaries, or large plots.

After a Phase 5-9 run exists, run from `backend/`:

```bash
flask index-research-artifacts
```

Optional owner assignment:

```bash
flask index-research-artifacts --user-id <supabase-user-id>
```

The command scans `experiments/runs/`, ignores `_resolved_configs`, and reads only whitelisted summary files such as `metrics.json`, `run_metadata.json`, explanation summaries, analysis summaries, model cards, and selected small CSV tables. It refuses raw dataset folders, processed dataset folders, parquet files, model binaries, archives, packet captures, executables, and image files.

Phase 10 exposes authenticated backend endpoints:

```text
GET /api/research/overview
GET /api/research/datasets
GET /api/research/experiments
GET /api/research/experiments/<id-or-run-id>
GET /api/research/results
GET /api/research/explainability/<sample_id>
GET /api/research/error-analysis
```

These endpoints can return valid empty states before any real experiment run has been indexed.

## Seed Policy

- Default seed: `42`.
- All train/validation/test splits must record the seed.
- All model configs must record the seed.
- Any non-deterministic behavior must be documented.

## Artifact Policy

Do not commit:

- Raw datasets.
- Processed datasets.
- Large generated plots unless they are final report figures.
- Model binaries.
- Packet captures.
- Executables or malware samples.

Commit:

- Config files.
- Documentation.
- Small summary tables.
- Final report figures when intentionally selected.
- Reproducibility scripts.

## What Will Be Reproducible

The first reproducible target will be:

- Network anomaly detection on CICIDS2017.
- Deterministic preprocessing.
- Baseline model comparison.
- Improved model comparison.
- Metrics and plots.
- Explainability examples generated from saved experiment runs.
- Error analysis for false positives, false negatives, high-confidence errors, and threshold tradeoffs.

Malware and steganography reproducibility will be added after the primary network track is stable.

## Phase 4 Data Pipeline Commands

Phase 4 adds the research data pipeline inside `ml-service`. These commands do not download datasets automatically.

From `ml-service/`:

```bash
python -m data.cli validate-manifest --manifest ../datasets/dataset_manifest.json
python -m data.cli inspect --dataset cicids2017 --manifest ../datasets/dataset_manifest.json
python -m data.cli preprocess --dataset cicids2017 --manifest ../datasets/dataset_manifest.json --seed 42
python -m data.cli validate-splits --dataset cicids2017 --manifest ../datasets/dataset_manifest.json
```

Expected processed outputs, when local raw files are present:

```text
datasets/processed/cicids2017/
├── train.parquet
├── val.parquet
├── test.parquet
└── metadata.json
```

These processed outputs are ignored by Git and should not be committed.
