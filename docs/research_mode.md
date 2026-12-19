# Research pages

The research pages of the website show summaries of the [experiments](../RESEARCH.md). They have nothing to do with the scans of your files.

## How results get there

```bash
cd backend
flask index-research-artifacts                       # visible to everyone who is signed in
flask index-research-artifacts --user-id <user-id>   # visible to one person
```

The command reads the small summary files in `experiments/runs/` and stores them in three tables: `research_experiments`, `model_versions` and `model_outputs`. It refuses data sets, trained models, network captures, programs and pictures.

Before the first run is loaded, the pages say that there are no results yet.

## Requests

All of them need a signed-in user.

| Request | Returns |
|---|---|
| `GET /api/research/overview` | Counts and the newest runs |
| `GET /api/research/datasets` | The data sets with their terms and limits |
| `GET /api/research/experiments` | All runs |
| `GET /api/research/experiments/<id>` | One run |
| `GET /api/research/results` | Measurements per model |
| `GET /api/research/explainability/<sample_id>` | Why a model decided |
| `GET /api/research/error-analysis` | False alarms and missed threats |
