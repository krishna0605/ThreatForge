---
title: ThreatForge ML Service
emoji: 🛡️
colorFrom: blue
colorTo: gray
sdk: docker
pinned: false
---

# ThreatForge ML Service

Rates files for [ThreatForge](https://github.com/krishna0605/ThreatForge). It reads them and never runs them.

| Address | File | Answer |
|---|---|---|
| `POST /predict` | Windows program | Score from 0 to 100, label, reasons |
| `POST /analyze/stego` | Picture | Whether it may hide data |
| `POST /analyze/network` | Network capture | Traffic summary and unusual patterns |
| `GET /health/live` | | Whether the service runs |
| `GET /health/ready` | | Whether every model is loaded |

The three `POST` addresses need the header `X-API-Key` and one file in the field `file`, up to 50 MB.

```json
{
  "filename": "tool.exe",
  "score": 93.4,
  "label": "malicious",
  "model_version": "2.0.0",
  "reasons": ["Its code is packed or encrypted (7.9 of 8)", "It has no digital signature"],
  "features": { "size": 61952, "sections": 3, "libraries": 4, "functions": 61, "signed": false }
}
```

From 50 a program is suspicious, from 80 malicious. What the models learned from and how good they are is described in [docs/models.md](https://github.com/krishna0605/ThreatForge/blob/main/docs/models.md).

## Run it

```bash
docker build -t threatforge-ml .
docker run -p 7860:7860 -e ML_API_KEY=choose-a-key threatforge-ml
```

Run the tests with `pytest tests/`, with `ML_API_KEY` set to any value.

## Models

The models are part of the release, in `app/ml/models`. `model_registry.json` lists their size, SHA-256 checksum, the values they read and their limits. The service checks all of this before it uses a model. If one is missing or changed, `/health/ready` reports it and the affected address answers `503 model_unavailable`. Nothing is downloaded while the service runs.

The scripts in `training/` build the models again from public data sets.
