# Explainability Layer

## Purpose

Phase 7 adds offline explanations for ThreatForge research experiment runs. The goal is to make model outputs easier to inspect in SOC-style workflows by connecting predictions to feature attribution, rule evidence, analyst summaries, and documented limitations.

This layer is research-facing. It does not change the frontend, backend, Supabase schema, dashboard, or live `/predict` behavior.

## Methods

ThreatForge selects explanation methods by model type:

- Tree and boosted models: SHAP first, feature importance fallback.
- Linear models: coefficient attribution.
- MLP models: LIME where possible.
- Autoencoder anomaly models: reconstruction-error contribution.
- YARA/rule baselines: safe rule metadata and score evidence.
- Hybrid YARA plus ML models: risk components plus rule evidence.
- Steganography heuristics: statistical signal explanations.

## Command

Run explanations after a Phase 5 or Phase 6 experiment has completed:

```bash
cd ml-service
python -m experiments.cli explain --run-dir ../experiments/runs/<run_id> --model xgboost_classifier --sample-count 20
```

## Outputs

Generated artifacts are written under the run directory:

```text
experiments/runs/<run_id>/explanations/
├── explanation_summary.json
├── explanation_quality.json
├── samples/
└── plots/
```

These files remain ignored by Git unless a later reporting phase intentionally promotes a small reviewed case study into the final report.

## Interpretation Boundary

Explanations are decision-support evidence, not proof of malicious activity. Feature attribution can be affected by correlated features, preprocessing choices, dataset artifacts, and model behavior. Analyst summaries are deterministic and cautious by design.
