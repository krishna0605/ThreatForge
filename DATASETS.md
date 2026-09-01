# Dataset Governance and Safety

## Status

The dataset governance layer is active. Raw datasets are present locally under ignored `datasets/raw/` paths, and Phase 4 processed splits now exist under ignored `datasets/processed/` paths for CICIDS2017, UNSW-NB15, EMBER feature vectors, and generated LSB stego metadata. Raw and processed artifacts remain local and must not be committed.

Project-wide safety and interpretation rules are maintained in [Ethics and Safety](ETHICS_AND_SAFETY.md), [Limitations](LIMITATIONS.md), and the dataset-specific [Safety Checklist](datasets/SAFETY_CHECKLIST.md). Dataset use must follow those documents before any report, demo, or public release.

## Dataset Priority Table

| Priority | Dataset | Task | Role | Status | Local Raw Path | Commit Raw | Commit Processed |
|---:|---|---|---|---|---|---|---|
| 1 | CICIDS2017 | Network anomaly detection | Primary first-report benchmark | Downloaded and processed locally | `datasets/raw/cicids2017/` | No | No |
| 2 | UNSW-NB15 | Network anomaly detection | Secondary validation benchmark | Downloaded and processed locally | `datasets/raw/unsw_nb15/` | No | No |
| 3 | EMBER | Malware feature classification | Secondary malware feature dataset | Downloaded and processed locally | `datasets/raw/ember/` | No | No |
| 4 | Generated LSB Stego | Steganography detection | Small controlled secondary examples | Generated and processed locally | `datasets/raw/generated_lsb_stego/` | No | No |
| 5 | ALASKA2 | Steganography detection | Realistic large image benchmark | Downloaded locally, not processed | `datasets/raw/alaska2/` | No | No |
| 6 | BOSSBase | Steganography detection | Classic steganalysis benchmark | Downloaded locally, not processed | `datasets/raw/bossbase/` | No | No |

## Source and Access Policy

Use official sources before mirrors whenever practical:

- CICIDS2017: https://www.unb.ca/cic/datasets/ids-2017.html
- UNSW-NB15: https://research.unsw.edu.au/projects/unsw-nb15-dataset
- EMBER: https://github.com/elastic/ember and https://arxiv.org/abs/1804.04637
- ALASKA2: https://signalprocessingsociety.org/publications-resources/data-challenges/alaska-2-steganalysis-challenge and https://alaska.utt.fr/
- BOSSBase: https://dde.binghamton.edu/download/

Before downloading, verify:

- Dataset terms allow research use.
- Any required account, request, or competition terms are acceptable.
- Local disk space is sufficient.
- Raw and processed files will remain ignored.
- No malware binaries or sensitive packet captures will be committed.

## Research Task Mapping

```mermaid
flowchart TD
    A["Research Tasks"] --> B["Task 1: Network Anomaly Detection"]
    A --> C["Task 2: Malware Feature Classification"]
    A --> D["Task 3: Steganography Detection"]

    B --> E["CICIDS2017 - primary"]
    B --> F["UNSW-NB15 - secondary"]
    C --> G["EMBER feature vectors"]
    D --> H["Generated LSB examples"]
    D --> I["ALASKA2"]
    D --> J["BOSSBase"]
```

## Dataset Flow

```mermaid
flowchart TD
    A["Official Dataset Source"] --> B["License and Safety Check"]
    B --> C{"Allowed for ThreatForge?"}
    C -- "No" --> D["Reject or Defer Dataset"]
    C -- "Yes" --> E["Add Dataset Card"]
    E --> F["Add Manifest Entry"]
    F --> G["Optional Local Download"]
    G --> H["Ignored raw/interim folder"]
    H --> I["Phase 4 Loader and Preprocessor"]
    I --> J["Processed ignored artifacts"]
    J --> K["Experiment configs and metrics"]
```

## Safety Classification

| Dataset | Safe on dev machine | Contains malware binaries | Requires isolated environment | Requires account | Notes |
|---|---|---|---|---|---|
| CICIDS2017 | Yes | No | No | Maybe | Packet captures and flow CSVs are still not committed. |
| UNSW-NB15 | Yes | No | No | No | Raw and processed files stay local. |
| EMBER | Yes, feature vectors only | No if using released features | No for features | No | Do not handle raw malware samples. |
| Generated LSB Stego | Yes | No | No | No | Generate only harmless synthetic/controlled examples later. |
| ALASKA2 | Yes | No | No | Kaggle/competition access may be needed | Large image dataset; deferred. |
| BOSSBase | Yes | No | No | Download request/access may be needed | Classic stego benchmark; deferred. |

## Dataset Cards

Detailed cards live in `datasets/cards/`:

- `cicids2017.md`
- `unsw_nb15.md`
- `ember.md`
- `alaska2.md`
- `bossbase.md`
- `generated_lsb_stego.md`

Each card records source, citation, task, expected file types, labels/classes, features, license notes, safety notes, known limitations, planned preprocessing, and related Phase 2 literature IDs.

## Manifest

The machine-readable registry is `datasets/dataset_manifest.json`.

Required fields include:

- `dataset_id`
- `name`
- `priority`
- `task`
- `status`
- `source_url`
- `license_or_terms`
- `raw_path`
- `interim_path`
- `processed_path`
- `download_required`
- `commit_raw`
- `commit_processed`
- `safe_to_handle_on_dev_machine`
- `contains_malware_binaries`
- `requires_isolated_environment`
- `requires_account`
- `planned_loader`
- `planned_preprocessor`
- `planned_splitter`
- `related_literature_ids`
- `notes`

Allowed statuses:

- `planned`
- `source_verified`
- `downloaded_local`
- `documented`
- `ready_for_phase_4`
- `deferred`

## Local Folder Policy

Tracked:

- `datasets/README.md`
- `datasets/SAFETY_CHECKLIST.md`
- `datasets/dataset_manifest.json`
- `datasets/cards/*.md`
- `.gitkeep` files

Ignored:

- `datasets/raw/`
- `datasets/interim/`
- `datasets/processed/`
- `datasets/external/`
- `datasets/sample_small/` unless an explicit tiny safe sample is approved later
- archives, packet captures, CSV/parquet/numpy/pickle files, model artifacts, binaries, and executables

## Dataset-Specific Notes

### CICIDS2017

Use as the required first dataset in Phase 4. It supports binary and optional multiclass network anomaly detection. Known risks include age, imbalance, possible artifacts, and leakage-prone features.

### UNSW-NB15

Use as secondary validation after CICIDS2017 is working. Its feature schema differs from CICIDS2017, so it should not block the first reproducible experiment.

### EMBER

Use only safe feature vectors or metadata. Do not use raw malware executables, do not execute binaries, and do not add malware download automation.

### ALASKA2, BOSSBase, and Generated LSB Stego

Treat steganography as secondary. Generated LSB examples are the easiest safe starting point. ALASKA2 and BOSSBase are stronger research datasets but can create storage, access, and compute overhead.

## Current Processed Outputs

Phase 4 generated local ignored split artifacts:

| Dataset | Processed Path | Rows After Cleaning | Train | Validation | Test |
|---|---|---:|---:|---:|---:|
| CICIDS2017 | `datasets/processed/cicids2017/` | 2,574,264 | 1,801,984 | 386,140 | 386,140 |
| UNSW-NB15 | `datasets/processed/unsw_nb15/` | 257,673 | 180,371 | 38,651 | 38,651 |
| EMBER | `datasets/processed/ember/` | 17,012 | 11,908 | 2,552 | 2,552 |
| Generated LSB Stego | `datasets/processed/generated_lsb_stego/` | 120 | 84 | 18 | 18 |

ALASKA2 and BOSSBase are present as local raw archives but remain unprocessed because the current stego implementation uses safe generated/statistical metadata and tensor-style `pixel_*` features.

## Phase 4 Pipeline Implementation

The research data pipeline lives in `ml-service/data/`.

Supported commands from `ml-service/`:

```bash
python -m data.cli validate-manifest --manifest ../datasets/dataset_manifest.json
python -m data.cli inspect --dataset cicids2017 --manifest ../datasets/dataset_manifest.json
python -m data.cli preprocess --dataset cicids2017 --manifest ../datasets/dataset_manifest.json --seed 42
python -m data.cli validate-splits --dataset cicids2017 --manifest ../datasets/dataset_manifest.json
```

The pipeline supports CICIDS2017 as the first required implementation target, with UNSW-NB15, EMBER feature-vector, and stego metadata support added as secondary/scaffolded paths. It does not download datasets and does not train models.
