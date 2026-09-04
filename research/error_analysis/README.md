# Error Analysis

Phase 8 adds reproducible error analysis for completed ThreatForge research runs. Generated analysis artifacts are written under `experiments/runs/<run_id>/analysis/<model>/` and remain ignored by Git.

Use this folder for reviewed summaries that are intentionally promoted from generated artifacts into the research report.

## Command

```bash
cd ml-service
python -m experiments.cli analyze --run-dir ../experiments/runs/<run_id> --model xgboost_classifier
```

## Generated Evidence

Phase 8 produces:

- binary and SOC-style metrics;
- multiclass metrics when labels exist;
- threshold tradeoffs;
- false-positive and false-negative tables;
- high-confidence error tables;
- class-confusion tables;
- case studies;
- ROC, PR, threshold, score distribution, and error summary plots.

## Reporting Boundary

Do not copy generated numbers into `RESULTS.md` or the final report until the run used real processed datasets and the artifacts have been reviewed.
