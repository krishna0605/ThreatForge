# ThreatForge Research Overview

## Research Title

ThreatForge: Explainable AI for Malware, Steganography, and Network Anomaly Detection in SOC Workflows

## Summary

ThreatForge is being converted from a production-style cybersecurity platform into an applied cybersecurity research prototype. The first research track focuses on explainable network anomaly detection for Security Operations Center (SOC) workflows. Malware feature classification and steganography detection remain secondary modules that support the broader system identity without expanding the first report beyond a manageable scope.

The research evaluates whether machine learning predictions can be made more useful to analysts by combining detection outputs, rule evidence, explanation methods, and SOC-style reporting.

## Motivation

SOC analysts often process high volumes of alerts from network telemetry, files, rules, threat feeds, and suspicious artifacts. Machine learning can help prioritize these signals, but black-box predictions create trust and usability problems. A detection result is more useful when it explains which features influenced the decision, how confident the system is, what evidence supports the risk score, and what action an analyst might take next.

ThreatForge investigates this problem as a research prototype, not as a production replacement for SOC, EDR, SIEM, or malware-analysis platforms.

## Research Questions

The detailed research questions are maintained in [research/research_questions.md](research/research_questions.md).

1. Can ThreatForge support explainable ML-based threat detection in SOC-style workflows using public cybersecurity datasets?
2. How accurately do ML models detect network anomalies, malware-like feature patterns, and steganographic indicators?
3. How do improved models compare with simple baselines and rule-based methods?
4. Can SHAP, LIME, and feature-importance explanations make predictions more interpretable?
5. Which classes and feature patterns cause false positives and false negatives?
6. Can raw predictions be converted into analyst-facing reports with confidence, evidence, and recommended action?

## System Overview

ThreatForge already includes a Next.js frontend, Flask backend, FastAPI-style ML service, Supabase/PostgreSQL storage, Redis support, YARA rule scanning, PDF reporting, and observability through Prometheus and Grafana. Phase 1 does not modify runtime behavior. It defines the research framing that later phases will use to add dataset pipelines, experiments, explainability, and research dashboard views.

```mermaid
flowchart TD
    A["Public cybersecurity datasets"] --> B["Preprocessing and splits"]
    B --> C["Baseline models"]
    B --> D["Improved models"]
    C --> E["Metrics and predictions"]
    D --> E
    E --> F["Explainability"]
    F --> G["SOC-style summaries"]
    F --> H["Research dashboard"]
    F --> I["PDF report"]
```

## Scope

The first research report uses Scope Option A from the master conversion README.

Primary scope:

- Explainable network anomaly detection for SOC workflows.
- Public datasets: CICIDS2017 first, UNSW-NB15 second.
- Models: majority baseline, Logistic Regression, Decision Tree, Random Forest, Isolation Forest, XGBoost or LightGBM.
- Explanations: SHAP, feature importance, and analyst-readable summaries.

Secondary scope:

- Malware feature classification using safe feature-vector datasets such as EMBER.
- YARA or rule-based evidence as part of hybrid explanation.
- Steganography detection using statistical image features and safe public datasets or generated examples.

Out of scope for the first report:

- Raw malware execution.
- Production SOC deployment.
- Claims of guaranteed detection.
- Offensive scanning or exploitation.
- Deep multimodal model research across all modules at once.

## Methodology Preview

Later phases will implement:

- Dataset documentation and preprocessing manifests.
- Deterministic train, validation, and test splits.
- Baseline model training and improved model comparison.
- Metrics including accuracy, precision, recall, F1, ROC-AUC, PR-AUC, FPR, FNR, and latency.
- SHAP, LIME, feature-importance, and rule-based explanations.
- Error analysis for false positives, false negatives, class confusion, and high-confidence wrong predictions.
- Research dashboard pages and report outputs.

## Expected Contributions

- A documented research prototype for explainable cybersecurity analytics.
- A reproducible public-dataset pipeline for network anomaly detection.
- Baseline and improved model comparisons.
- Analyst-readable explanations for model and rule outputs.
- SOC-style reporting that turns predictions into evidence, confidence, and recommended action.
- Honest limitations and safety documentation.

## Limitations Preview

No experimental claims are made in Phase 1. Dataset realism, class imbalance, feature leakage, model generalization, explanation faithfulness, and deployment safety will be evaluated in later phases.

## Detailed Files

- [Problem Statement](research/problem_statement.md)
- [Research Questions](research/research_questions.md)
- [Experiment Task Design](research/experiment_design/tasks.md)
- [Literature Review System](research/literature_review/README.md)
- [Related Work Draft](research/literature_review/related_work.md)
- [Dataset Plan](DATASETS.md)
- [Reproducibility Plan](REPRODUCIBILITY.md)
- [Limitations](LIMITATIONS.md)
- [Ethics and Safety](ETHICS_AND_SAFETY.md)
- [Results Placeholder](RESULTS.md)
