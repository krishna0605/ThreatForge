# Run the experiments yourself

You need Python 3.11 and enough disk space for the data sets. Nothing is downloaded on its own.

```bash
cd ml-service
pip install -r requirements-research.txt
```

## 1. Get a data set

Start with CICIDS2017. [DATASETS.md](DATASETS.md) lists the sources and their terms. Put the files into `datasets/raw/cicids2017/`.

## 2. Clean and split it

In `ml-service/`:

```bash
python -m data.cli validate-manifest --manifest ../datasets/dataset_manifest.json
python -m data.cli preprocess --dataset cicids2017 --manifest ../datasets/dataset_manifest.json --seed 42
python -m data.cli validate-splits --dataset cicids2017 --manifest ../datasets/dataset_manifest.json
```

This writes `train.parquet`, `val.parquet`, `test.parquet` and `metadata.json` into `datasets/processed/cicids2017/`.

## 3. Train, explain and analyze

In the main folder, all in one command:

```bash
python experiments/run_experiment.py --config experiments/configs/network_xgboost_cicids2017.json --model xgboost_classifier --explain --analyze
```

`--dry-run` only checks the settings and the data. `scripts/reproduce_network_results.sh` and `scripts/reproduce_network_results.ps1` run the same command.

The single steps, in `ml-service/`:

```bash
python -m experiments.cli run --config ../experiments/configs/network_baselines_cicids2017.json
python -m experiments.cli explain --run-dir ../experiments/runs/<run_id> --model random_forest --sample-count 20
python -m experiments.cli analyze --run-dir ../experiments/runs/<run_id> --model random_forest
python -m experiments.cli compare --metrics-dir ../experiments/metrics
```

## 4. Look at the run

Every run gets its own folder in `experiments/runs/`:

| File or folder | Contents |
|---|---|
| `config.json`, `run_metadata.json` | Settings, seed and time |
| `metrics.json`, `tables/`, `plots/` | Measurements and charts |
| `predictions_test.parquet` | The decision for every test row |
| `models/`, `model_cards/` | The trained models and a short description of each |
| `explanations/` | Why the model decided, for single examples and overall |
| `analysis/` | False alarms, missed threats, thresholds and case studies |
| `reproducibility_manifest.json`, `environment_snapshot.json`, `command_log.txt` | Everything needed to repeat the run |

## 5. Show it on the website

In `backend/`:

```bash
flask index-research-artifacts
```

This loads the summaries into the database. Data sets and trained models are never loaded. [docs/research_mode.md](docs/research_mode.md) has the details.

## Rules

- The seed is 42 everywhere. Every run records it.
- Data sets, trained models, network captures and programs are never committed.
