# Improved Models

## Purpose

Phase 6 adds the first improved model layer for ThreatForge research experiments. The goal is to compare stronger boosted models against the Phase 5 baselines without changing dataset splits or evaluation metrics.

## First Improved Model Family

ThreatForge uses XGBoost first because it is a strong tabular-data model for cybersecurity benchmark features, works well with flow and metadata-style inputs, and can later support SHAP explanations.

Phase 6 now includes XGBoost, LightGBM, MLP, autoencoder anomaly detection, hybrid YARA plus ML risk scoring, stego statistical ensemble, and a guarded small-CNN path. SHAP, LIME, and hyperparameter search remain outside this phase.

## Research Modules

Phase 6 includes configs for:

- Network anomaly detection on CICIDS2017.
- Malware feature classification on EMBER-style feature vectors.
- Steganography detection on generated/statistical feature metadata.

Only the network track is required for the first real improved-model result. Malware and steganography run when their Phase 4 processed splits exist locally.

## Reproducibility

Run from `ml-service/`:

```bash
python -m experiments.cli run --config ../experiments/configs/network_xgboost_cicids2017.json
python -m experiments.cli run --config ../experiments/configs/network_lightgbm_cicids2017.json
python -m experiments.cli run --config ../experiments/configs/network_mlp_cicids2017.json
python -m experiments.cli run --config ../experiments/configs/network_autoencoder_cicids2017.json
python -m experiments.cli compare --metrics-dir ../experiments/metrics
```

Generated model binaries, predictions, metrics, and plots stay ignored by Git.
