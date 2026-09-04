# Metric Definitions

## Binary Metrics

- Accuracy: proportion of correct predictions.
- Precision: proportion of predicted attacks that are truly attacks.
- Recall: proportion of true attacks detected.
- F1: harmonic mean of precision and recall.
- ROC-AUC: ranking quality across false-positive and true-positive rates.
- PR-AUC: precision-recall ranking quality, useful for imbalanced datasets.
- False positive rate: benign samples incorrectly marked suspicious.
- False negative rate: attack samples incorrectly marked benign.
- Specificity: true benign rate.
- Negative predictive value: proportion of predicted benign samples that are truly benign.
- Balanced accuracy: average of recall for both classes.
- Matthews correlation coefficient: balanced correlation-style classification score.

## SOC-Style Metrics

- Alert volume: number of predicted positives.
- Missed threat count: false negatives.
- False alert count: false positives.
- Review burden: predicted positive rate.
- High-confidence error count: confident wrong predictions that require extra scrutiny.
- Latency: model inference time from experiment metrics.
- Explanation coverage: number of samples with Phase 7 explanations.

## Threshold Metrics

Threshold analysis recalculates precision, recall, F1, FPR, FNR, alert volume, false positives, and false negatives across decision thresholds.
