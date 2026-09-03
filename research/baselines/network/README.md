# Network Baselines

## Purpose

This folder documents the Phase 5 network anomaly detection baselines for the primary ThreatForge research track.

The goal is not to claim state-of-the-art performance. The goal is to establish a clear, reproducible comparison floor before Phase 6 adds improved boosted models.

## Dataset

Primary dataset:

- CICIDS2017.

Required local input is the ignored CICIDS2017 processed split directory produced by the Phase 4 data pipeline. The split files and metadata remain local and are not committed.

## Baseline Models

Phase 5 evaluates:

| Model | Reason |
|---|---|
| Majority classifier | Sanity baseline showing the value of doing better than the dominant class. |
| Logistic Regression | Simple linear supervised baseline. |
| Decision Tree | Interpretable supervised tree baseline. |
| Random Forest | Strong classical tabular baseline. |
| Isolation Forest | Unsupervised anomaly-style baseline. |

## Metrics

Metrics include:

- Accuracy.
- Precision.
- Recall.
- F1-score.
- ROC-AUC.
- PR-AUC.
- False positive rate.
- False negative rate.
- Confusion matrix.
- Latency per sample.

## Reproducibility Command

Run from `ml-service/`:

```bash
python -m experiments.cli run --config ../experiments/configs/network_baselines_cicids2017.json
```

Generated run artifacts are written under `experiments/runs/<run_id>/` and are not committed.

## Boundary

Phase 5 does not include XGBoost, LightGBM, SHAP, LIME, dashboard changes, backend APIs, or app model-registry changes. Those belong to later phases.
