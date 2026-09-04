# Class Confusion

Class-confusion analysis is generated only when processed test data includes `target_multiclass`.

Phase 8 generated source:

```text
experiments/runs/<run_id>/analysis/<model>/tables/class_confusion.csv
experiments/runs/<run_id>/analysis/<model>/tables/multiclass_metrics.csv
```

Review checklist:

- Identify classes with low recall.
- Compare minority-class support against performance.
- Watch for classes that collapse into the binary benign/attack mapping.
- Record dataset limitations before making any broad claim.

Reviewed findings will be added here after real dataset runs are completed.
