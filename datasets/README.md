# Datasets Directory

This directory stores dataset governance metadata and local-only dataset folders for ThreatForge research.

## Tracked Files

The following files are intended to be committed:

- `README.md`
- `SAFETY_CHECKLIST.md`
- `dataset_manifest.json`
- `cards/*.md`
- `.gitkeep` placeholders

## Local-Only Folders

The following folders are for local data only and are ignored by Git:

```text
datasets/
├── raw/
├── interim/
├── processed/
├── external/
└── sample_small/
```

Do not commit raw datasets, processed datasets, archives, packet captures, executable files, malware samples, model artifacts, or large generated files.

Phase 15 provides the project-wide safety layer in `../ETHICS_AND_SAFETY.md`, `../LIMITATIONS.md`, and `../research/safety/README.md`; this directory keeps the dataset-specific implementation rules.

## Planned Structure

```text
datasets/
├── README.md
├── SAFETY_CHECKLIST.md
├── dataset_manifest.json
├── cards/
│   ├── cicids2017.md
│   ├── unsw_nb15.md
│   ├── ember.md
│   ├── alaska2.md
│   ├── bossbase.md
│   └── generated_lsb_stego.md
├── raw/
├── interim/
├── processed/
├── external/
└── sample_small/
```

## First Dataset to Use

CICIDS2017 is the first dataset planned for Phase 4 because it directly supports the primary research track: explainable network anomaly detection for SOC-style workflows.

## Research Pipeline Commands

From `ml-service/`:

```bash
python -m data.cli validate-manifest --manifest ../datasets/dataset_manifest.json
python -m data.cli inspect --dataset cicids2017 --manifest ../datasets/dataset_manifest.json
python -m data.cli preprocess --dataset cicids2017 --manifest ../datasets/dataset_manifest.json --seed 42
python -m data.cli validate-splits --dataset cicids2017 --manifest ../datasets/dataset_manifest.json
```

`inspect` is safe to run before downloading data. It reports whether local raw files exist. `preprocess` requires manually downloaded local dataset files and writes ignored artifacts under `datasets/processed/<dataset_id>/`.
