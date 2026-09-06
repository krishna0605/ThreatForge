# Research Mode

ThreatForge research mode is a dashboard-facing layer for curated research metadata. It is separate from the live scan flow, ML-service `/predict` behavior, raw datasets, and model-training commands.

## Phase 10 Backend Boundary

Phase 10 provides authenticated backend APIs under `/api/research/*`.

These APIs may expose:

- Dataset governance metadata from `datasets/dataset_manifest.json`.
- Experiment and model summaries indexed into Supabase.
- Selected explanation and error-analysis rows.
- Repo-relative paths to small summary artifacts.

These APIs must not expose:

- `datasets/raw/*`
- `datasets/processed/*`
- `.parquet`
- `.joblib`
- `.pkl`
- Packet captures.
- Executables or malware binaries.
- Raw image datasets.

## Indexing Flow

After local experiment runs exist:

```bash
cd backend
flask index-research-artifacts
```

The indexer scans `experiments/runs/`, skips `_resolved_configs`, reads small summary files, and upserts rows into:

- `research_experiments`
- `model_versions`
- `model_outputs`

If no runs exist yet, the research APIs still return valid pending states.

## Frontend Handoff

Phase 12 should call the backend APIs through the existing authenticated API helper. Research pages should treat missing experiments, explanations, and error analysis as normal pending states, not fatal errors.

The first useful frontend page can be built from:

- `GET /api/research/overview`
- `GET /api/research/datasets`
- `GET /api/research/results`

Detailed experiment, explanation, and error-analysis pages should only show real values after runs have been indexed.
