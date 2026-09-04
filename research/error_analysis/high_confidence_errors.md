# High-Confidence Errors

High-confidence errors are incorrect predictions made with strong model confidence.

Phase 8 generated source:

```text
experiments/runs/<run_id>/analysis/<model>/tables/high_confidence_errors.csv
```

Default threshold:

- predicted positive error: score >= 0.90
- predicted negative error: score <= 0.10

Review checklist:

- Treat these as the most important failures for manual analysis.
- Compare top features and explanations against correct high-confidence predictions.
- Check whether these errors suggest dataset artifacts, leakage, weak labels, or model overconfidence.

Reviewed findings will be added here after real dataset runs are completed.
