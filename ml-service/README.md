# ThreatForge research pipeline

Prepares public data sets, trains and compares models on them, and explains their answers. The results are in [RESULTS.md](../RESULTS.md) and on the research pages of the website.

Files that people upload are not scanned here. That is the job of [`hf-ml-service/`](../hf-ml-service).

## Set up

```bash
pip install -r requirements-research.txt
```

Download the data sets by hand from their official pages into `datasets/raw/<dataset_id>/`. This folder and `datasets/processed/` are not part of the repository.

## Prepare data

Run these in `ml-service/`:

```bash
python -m data.cli validate-manifest --manifest ../datasets/dataset_manifest.json
python -m data.cli inspect --dataset cicids2017 --manifest ../datasets/dataset_manifest.json
python -m data.cli preprocess --dataset cicids2017 --manifest ../datasets/dataset_manifest.json --seed 42
python -m data.cli validate-splits --dataset cicids2017 --manifest ../datasets/dataset_manifest.json
```

The experiments that use the data are described in [docs/research_mode.md](../docs/research_mode.md).

## Read the results over HTTP

```bash
ML_API_KEY=choose-a-key uvicorn app.main:app --port 7861
```

| Address | Answer |
|---|---|
| `GET /research/metrics` | Results of every experiment |
| `GET /research/models` | Models that were compared |
| `POST /research/explain` | Explains the answers of one finished experiment |
| `GET /health` | Whether the service runs |

The research addresses need the header `X-API-Key`. They only return summaries, never data sets or trained models.

```bash
curl -X POST http://localhost:7861/research/explain \
  -H "X-API-Key: $ML_API_KEY" -H "Content-Type: application/json" \
  -d '{"run_dir": "experiments/runs/<run_id>", "model": "xgboost_classifier", "sample_count": 20, "top_k": 5}'
```
