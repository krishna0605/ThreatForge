# Explanation Schema

Every Phase 7 sample explanation uses the same JSON shape so later phases can reuse the artifacts for error analysis, research APIs, frontend research pages, and PDF reports.

```json
{
  "sample_id": "test-000001",
  "task": "network_anomaly_detection",
  "dataset": "cicids2017",
  "model": "xgboost_classifier",
  "prediction": 1,
  "prediction_label": "suspicious",
  "confidence": 0.91,
  "risk_score": 0.91,
  "top_features": [
    {
      "feature": "flow_duration",
      "value": 123.0,
      "impact": 0.18,
      "direction": "increases_risk",
      "method": "shap"
    }
  ],
  "rule_matches": [],
  "analyst_explanation": "The model marked this sample as suspicious mainly because selected flow features increased the risk score.",
  "recommended_action": "Review the related flow context and compare with normal traffic for the same source.",
  "limitations": [
    "This explanation is a feature-attribution aid, not proof of malicious activity."
  ]
}
```

Required top-level fields:

- `sample_id`
- `task`
- `dataset`
- `model`
- `prediction`
- `confidence`
- `risk_score`
- `top_features`
- `rule_matches`
- `analyst_explanation`
- `recommended_action`
- `limitations`

Each `top_features` entry must include:

- `feature`
- `value`
- `impact`
- `direction`

The optional `method` field records how the attribution was generated, such as `shap`, `lime`, `coefficient`, `permutation`, `rule`, `heuristic`, or `reconstruction_error`.
