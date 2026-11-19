---
title: ThreatForge ML Service
emoji: 🛡️
colorFrom: blue
colorTo: gray
sdk: docker
pinned: false
---

# ThreatForge ML Service

This is the AI microservice for the ThreatForge cybersecurity platform. It provides file analysis capabilities using static analysis (PE headers, entropy) and machine learning models.

## API Endpoints

### `POST /predict`
Upload a file to get a threat score and classification.

**Request:** `multipart/form-data` with `file` field.

**Response:**
```json
{
  "filename": "suspicious.exe",
  "score": 85,
  "label": "malicious",
  "features": {
    "entropy": 7.2,
    "size": 10240,
    "suspicious_sections": true
  }
}
```

Optional research mode can be enabled with `research_mode=true` as a query parameter or multipart form field:

```bash
curl -X POST "http://localhost:7860/predict?research_mode=true" \
  -H "X-API-Key: $ML_API_KEY" \
  -F "file=@sample.exe"
```

When enabled, the response keeps the normal prediction fields and adds a lightweight `explanation` object based on the same static indicators already calculated during inference. This runtime explanation does not run SHAP or LIME and should be treated as decision-support context, not proof of malicious activity.

### Research API Endpoints

Phase 11 adds API-key protected research endpoints for local experiment metadata:

- `GET /research/metrics`: lists summarized Phase 5-9 experiment metrics from ignored local artifacts.
- `GET /research/models`: lists runtime model-registry entries and research model summaries.
- `POST /research/explain`: generates Phase 7 explanations for a completed experiment run.

Example:

```bash
curl -H "X-API-Key: $ML_API_KEY" http://localhost:7860/research/metrics
curl -H "X-API-Key: $ML_API_KEY" http://localhost:7860/research/models
curl -X POST http://localhost:7860/research/explain \
  -H "X-API-Key: $ML_API_KEY" \
  -H "Content-Type: application/json" \
  -d "{\"run_dir\":\"experiments/runs/<run_id>\",\"model\":\"xgboost_classifier\",\"sample_count\":20,\"top_k\":5}"
```

The research endpoints expose summary metadata only. They do not expose raw datasets, processed parquet files, packet captures, image datasets, archives, or model binaries.

### Prometheus Metrics

The service exposes Prometheus metrics at `/metrics`. Phase 11 adds:

- `ml_explanation_duration_seconds`
- `ml_explanation_total`
- `ml_research_api_total`
- `ml_model_load_status`

Existing inference metrics remain available:

- `ml_inference_duration_seconds`
- `ml_inference_total`
- `ml_model_loads_total`

## Research Data Pipeline

The research data pipeline is separate from the `/predict` API. It prepares public benchmark datasets for later experiments and does not train models.

From this `ml-service/` directory:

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
