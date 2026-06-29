# Research Questions

## Primary Research Question

Can ThreatForge support explainable machine-learning-based threat detection in SOC-style workflows using public cybersecurity datasets?

## RQ1: Detection Performance

How accurately do machine learning models detect network anomalies, malware-like feature patterns, and steganographic indicators?

Primary evaluation focus:

- Network anomaly detection on CICIDS2017.
- Secondary evaluation on UNSW-NB15 if time allows.
- Malware and steganography as secondary modules.

## RQ2: Baseline Comparison

How do improved models compare with simple baselines and rule-based methods?

Planned comparisons:

- Majority classifier.
- Logistic Regression.
- Decision Tree.
- Random Forest.
- Isolation Forest.
- XGBoost or LightGBM.
- YARA-only or rule-based scoring for malware where appropriate.

## RQ3: Explainability

Can SHAP, LIME, and feature-importance explanations make threat-detection predictions more interpretable?

Planned explanation outputs:

- Top contributing features.
- Feature impact direction.
- Model confidence.
- Rule matches where available.
- Analyst-readable summary.
- Recommended action.

## RQ4: False Positives and False Negatives

Which classes, feature patterns, and confidence ranges cause false positives and false negatives?

Planned analysis:

- Confusion matrix.
- False-positive rate.
- False-negative rate.
- High-confidence wrong predictions.
- Minority-class performance.
- Possible feature leakage.
- Threshold tradeoffs.

Phase 8 implementation output:

- `false_positives.csv`.
- `false_negatives.csv`.
- `high_confidence_errors.csv`.
- `class_confusion.csv` when multiclass labels exist.
- `threshold_tradeoffs.csv`.
- `case_studies.csv`.
- `analysis_summary.json`.

## RQ5: SOC Usefulness

Can raw predictions be converted into useful analyst-facing reports with confidence, evidence, and recommended action?

Planned outputs:

- Research dashboard summaries.
- PDF report sections.
- Evidence table.
- Top-feature explanation.
- Limitation warning.
- Recommended action.

## Optional Advanced Questions

These are not required for the first report:

- Does a hybrid YARA plus ML risk score outperform either method alone?
- Do explanations remain stable across similar samples?
- Can cross-dataset validation show generalization from CICIDS2017 to UNSW-NB15?
- Can LLM-assisted analyst summaries improve readability without overstating certainty?
- Can MITRE ATT&CK mapping improve the usefulness of report outputs?

## Mapping to Evaluation Metrics

| Research Question | Required Evidence | Metrics or Outputs |
|---|---|---|
| RQ1 | Detection performance by task and model | Accuracy, precision, recall, F1, ROC-AUC, PR-AUC |
| RQ2 | Baseline vs improved model comparison | Model comparison table, delta in F1, delta in FPR/FNR |
| RQ3 | Explanation usefulness | Explanation coverage, top-k feature stability, case studies |
| RQ4 | Failure modes | Confusion matrix, FPR, FNR, error summaries |
| RQ5 | Analyst usefulness | Report completeness, latency, evidence quality, summary readability |

## Phase 1 Boundary

Phase 1 defines these questions but does not answer them. Later phases must add datasets, experiments, metrics, plots, and error analysis before any performance claims are made.
