# False Negatives

False negatives are attack or suspicious samples that a model marks as benign.

Phase 8 generated source:

```text
experiments/runs/<run_id>/analysis/<model>/tables/false_negatives.csv
```

Review checklist:

- Sort by confidence.
- Identify missed attack classes or weak feature patterns.
- Compare explanations with false-positive explanations.
- Check whether threshold changes improve recall at an acceptable alert-volume cost.

Reviewed findings will be added here after real dataset runs are completed.
