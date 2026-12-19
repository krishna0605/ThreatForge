# Results

All values were measured on public data sets, on a part of the data the models had not seen during training. They describe these data sets. They do not promise how well a model works on your network or your files. [Limitations](LIMITATIONS.md) explains why.

## Network attacks

The main topic, measured on CICIDS2017.

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC |
|---|---:|---:|---:|---:|---:|---:|
| Random forest (baseline) | 0.9987 | 0.9966 | 0.9953 | 0.9960 | 0.9998 | 0.9981 |
| XGBoost | 0.9991 | 0.9965 | 0.9982 | 0.9973 | 1.0000 | 0.9999 |

XGBoost finds slightly more attacks than the baseline at almost the same precision. The data was recorded in a lab, which makes it easier than real traffic.

## Malware

A side topic, measured on EMBER features. No malware was run or stored.

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC |
|---|---:|---:|---:|---:|---:|---:|
| YARA and machine learning combined | 0.5729 | 0.0000 | 0.0000 | 0.0000 | 0.9794 | 0.9769 |

The model ranks malware well, which the ROC-AUC shows. Its fixed threshold is far too high, so it flags nothing. This result is not usable without a new threshold. The live scanner does not use this model.

## Data hidden in pictures

A side topic, measured on a small set of generated examples.

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC |
|---|---:|---:|---:|---:|---:|---:|
| Statistical ensemble | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

The examples are simple and few. The perfect score says nothing about real photos.

## Which runs these are

| Topic | Run |
|---|---|
| Network, random forest | `network_baselines_cicids2017_20260608T162505159861Z` |
| Network, XGBoost | `network_xgboost_cicids2017_20260608T165149227451Z` |
| Malware | `malware_hybrid_yara_ml_ember_20260608T163050636573Z` |
| Hidden data | `stego_statistical_ensemble_generated_lsb_20260608T163153108174Z` |

The run folders are large and stay out of the repository. [REPRODUCIBILITY.md](REPRODUCIBILITY.md) shows how to create your own.

The models of the live scanner are described in [docs/models.md](docs/models.md).
