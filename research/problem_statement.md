# Problem Statement

## Background

Security Operations Center (SOC) teams investigate alerts from network flows, endpoint files, malware signatures, rules, threat intelligence feeds, and suspicious digital artifacts. Machine learning can support this work by detecting patterns that are difficult to capture with fixed rules alone. However, model predictions are often difficult for analysts to trust when they do not explain which evidence influenced a decision.

ThreatForge already includes practical cybersecurity components such as file scanning, YARA rules, machine learning inference, dashboards, reports, authentication, and observability. Phase 1 reframes those components as part of a research prototype that can evaluate detection quality, explainability, and analyst-facing usefulness.

## Core Problem

Many cybersecurity ML systems emphasize prediction performance but provide limited explanation for the analyst. A label such as `malicious`, `anomalous`, or `high risk` is not enough in SOC-style workflows. Analysts need to know why a model produced a prediction, which features or rules contributed, how confident the system is, what uncertainty remains, and what next action is reasonable.

The core research problem is:

> How can ThreatForge combine machine learning detection, rule evidence, explainability, and SOC-style reporting to make threat-detection outputs more interpretable and useful for analysts?

## Why This Matters

Explainability matters because:

- False positives can create alert fatigue.
- False negatives can hide real threats.
- Black-box predictions can reduce analyst trust.
- Dataset-specific performance may not generalize to real environments.
- Security teams need evidence, context, and recommended action rather than a single score.

Research-grade evaluation requires more than a working demo. It requires documented datasets, baselines, metrics, reproducible experiments, limitations, and error analysis.

## ThreatForge Research Position

ThreatForge will be positioned as an applied cybersecurity research prototype. It evaluates how ML-based detection can be paired with explanation methods and analyst-readable reporting.

The prototype will combine:

- ML model predictions.
- Rule-based evidence such as YARA matches where appropriate.
- Confidence and risk scoring.
- Top feature explanations.
- False-positive and false-negative analysis.
- SOC-style reports that summarize evidence and recommended action.

ThreatForge should use careful language such as `research prototype`, `evaluates`, `observed performance`, and `benchmark dataset results`.

## Primary Scope

The first research report will focus on explainable network anomaly detection for SOC workflows.

Primary track:

- Dataset focus: CICIDS2017 first, UNSW-NB15 second.
- Model focus: classical baselines and improved tree/boosted models.
- Explanation focus: SHAP, feature importance, and analyst summaries.
- Evaluation focus: performance, false positives, false negatives, latency, and interpretation.

## Secondary Scope

Malware feature classification and steganography detection remain secondary modules.

Malware scope:

- Use safe feature-vector datasets such as EMBER.
- Use metadata, static PE features, and rule evidence.
- Do not execute malware samples.

Steganography scope:

- Use statistical image features, public datasets, or generated safe examples.
- Treat CNN-based work as optional later work.

## Non-Goals

ThreatForge Phase 1 does not claim to be:

- A production Endpoint Detection and Response platform.
- A replacement for SOC, SIEM, EDR, malware-analysis, or incident-response tooling.
- A live malware execution platform.
- A guarantee of real-world attack detection.
- A system for unauthorized scanning, exploitation, or offensive activity.
- A completed empirical study with final experimental results.
