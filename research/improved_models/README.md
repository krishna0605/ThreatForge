# Improved Models

## Purpose

The improved models are compared with the baselines without changing dataset splits or evaluation metrics.

## First Improved Model Family

ThreatForge uses XGBoost first because it is a strong tabular-data model for cybersecurity benchmark features, works well with flow and metadata-style inputs, and can later support SHAP explanations.

They include XGBoost, LightGBM, MLP, autoencoder anomaly detection, hybrid YARA plus ML risk scoring, stego statistical ensemble, and a guarded small-CNN path.

## Research Modules

There are settings for:

- Network anomaly detection on CICIDS2017.
- Malware feature classification on EMBER-style feature vectors.
- Steganography detection on generated/statistical feature metadata.

Each one needs the processed data set on your computer.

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
