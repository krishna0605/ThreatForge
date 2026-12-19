# Experiments

`configs/` holds one settings file per experiment. The code that runs them is in [`ml-service/experiments`](../ml-service/experiments).

| Topic | Settings |
|---|---|
| Network | `network_baselines_cicids2017`, `network_xgboost_cicids2017`, `network_lightgbm_cicids2017`, `network_mlp_cicids2017`, `network_autoencoder_cicids2017` |
| Malware | `malware_baselines_ember`, `malware_xgboost_ember`, `malware_lightgbm_ember`, `malware_hybrid_yara_ml_ember` |
| Hidden data | `stego_baselines_generated_lsb`, `stego_xgboost_generated_lsb`, `stego_statistical_ensemble_generated_lsb`, `stego_small_cnn_generated_lsb` |

```bash
python experiments/run_experiment.py --config experiments/configs/network_xgboost_cicids2017.json --model xgboost_classifier --explain --analyze
```

Results go to `runs/` and `metrics/`. Both stay out of the repository, because they are large. [REPRODUCIBILITY.md](../REPRODUCIBILITY.md) explains every step.
