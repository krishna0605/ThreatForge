# Reproduction Scripts

This folder contains reviewer-facing scripts for reproducing ThreatForge research results after datasets have been obtained and preprocessed locally.

## Primary Network Reproduction

Windows PowerShell:

```powershell
.\scripts\reproduce_network_results.ps1
```

Unix-like shell:

```bash
bash scripts/reproduce_network_results.sh
```

The scripts check that processed CICIDS2017 files exist, then run:

```bash
python experiments/run_experiment.py --config experiments/configs/network_xgboost_cicids2017.json --model xgboost_classifier --explain --analyze
```

They do not download datasets, install dependencies, or commit generated artifacts.

If processed data is missing, run:

```bash
cd ml-service
python -m data.cli preprocess --dataset cicids2017 --manifest ../datasets/dataset_manifest.json --seed 42
```
