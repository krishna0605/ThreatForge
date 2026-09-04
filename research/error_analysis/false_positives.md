# False Positives

False positives are benign samples that a model marks as suspicious.

Phase 8 generated source:

```text
experiments/runs/<run_id>/analysis/<model>/tables/false_positives.csv
```

Review checklist:

- Sort by confidence.
- Inspect repeated feature patterns.
- Check whether Phase 7 explanations point to plausible but misleading signals.
- Note whether threshold changes reduce false alerts without excessive missed threats.

Reviewed findings will be added here after real dataset runs are completed.
