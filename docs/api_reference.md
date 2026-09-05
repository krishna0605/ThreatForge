# API Reference

This file documents research APIs added in Phase 10. Existing auth, scan, report, rule, dashboard, settings, and notification endpoints remain unchanged.

## Report Research Evidence

Phase 13 extends scan/report JSON payloads with an optional `research_evidence` object used by the client-side PDF exporter.

Affected endpoints:

- `GET /api/scans/<scan_id>`
- `GET /api/scans/<scan_id>/report`
- `GET /api/reports/<report_id>`
- `GET /api/shared/<token>`

When evidence is available, the object can include prediction label, risk score, confidence, top features, matched rules, analyst explanation, recommended action, optional MITRE ATT&CK mappings, limitations, and repo-relative artifact references. When unavailable, `enabled` is `false` and the payload includes a limitation explaining that research artifacts were not available.

The backend must not expose raw dataset files, processed parquet files, model binaries, packet captures, image datasets, archives, or absolute local paths in `research_evidence`.

`GET /api/scans/<scan_id>/export/pdf` remains a compatibility endpoint. PDF generation is performed in the frontend through lazy-loaded client-side code.

## Research APIs

All research endpoints require the normal authenticated backend JWT.

### `GET /api/research/overview`

Returns research title, primary task, summary, research questions, indexed artifact counts, latest experiment, and artifact availability flags.

Empty indexed-state response is valid and expected before real experiment runs are indexed.

### `GET /api/research/datasets`

Returns dataset governance records from `datasets/dataset_manifest.json`.

Supported query parameters:

- `task`
- `priority`
- `status`

The response uses repo-relative paths only and does not list raw dataset files.

### `GET /api/research/experiments`

Returns paginated indexed experiment runs.

Supported query parameters:

- `dataset_id`
- `task`
- `model`
- `stage`
- `status`
- `page`
- `per_page`

`per_page` is capped at `100`.

### `GET /api/research/experiments/<id-or-run-id>`

Returns one indexed experiment run with model summaries, artifact availability, metrics summary, and limitations.

Missing runs return:

```json
{
  "error": "Research experiment not found",
  "code": "research_experiment_not_found"
}
```

### `GET /api/research/results`

Returns flattened model metrics for comparison tables.

Supported query parameters:

- `dataset_id`
- `task`
- `model`
- `stage`

### `GET /api/research/explainability/<sample_id>`

Returns one indexed sample explanation.

Supported query parameters:

- `experiment_id`
- `run_id`
- `model`

Missing explanations return `404`.

### `GET /api/research/error-analysis`

Returns indexed false-positive, false-negative, high-confidence error, and case-study rows.

Supported query parameters:

- `experiment_id`
- `run_id`
- `model`
- `error_type`
- `limit`

`limit` is capped at `100`.

## Error Shape

Research API errors use:

```json
{
  "error": "Human-readable message",
  "code": "machine_readable_code"
}
```

List endpoints return empty arrays with `200` when no research artifacts are indexed.

## ML-Service Research APIs

Phase 11 adds research-facing endpoints to the FastAPI ML-service. These endpoints use the ML-service API key, not the backend JWT.

Required header:

```http
X-API-Key: <ML_API_KEY>
```

### `GET /research/metrics`

Returns summarized local experiment metrics from generated Phase 5-9 artifacts.

Supported query parameters:

- `dataset_id`
- `task`
- `model`
- `stage`
- `limit`

The endpoint returns empty metrics with `200` when no local runs exist.

### `GET /research/models`

Returns runtime model-registry metadata and research model summaries.

Supported query parameters:

- `source`: `all`, `runtime`, or `research`
- `task`
- `active_only`

Runtime models come from the ML-service model registry. Research models come from local generated metrics summaries.

### `POST /research/explain`

Generates Phase 7 explanations for a completed experiment run.

Request:

```json
{
  "run_dir": "experiments/runs/<run_id>",
  "model": "xgboost_classifier",
  "sample_count": 20,
  "top_k": 5
}
```

The endpoint validates that `run_dir` resolves under `experiments/runs`, rejects `_resolved_configs`, and never exposes model binaries or raw dataset files.

### `POST /predict?research_mode=true`

Adds opt-in runtime explanation context to the existing malware prediction response.

Default `/predict` responses are unchanged. Research mode adds a lightweight explanation from existing static indicators and does not run SHAP or LIME.

## ML-Service Research Error Shape

New ML-service research API errors use:

```json
{
  "error": {
    "code": "machine_readable_code",
    "message": "Human-readable message",
    "details": {}
  }
}
```

Auth failures still use the existing ML-service API-key behavior.
