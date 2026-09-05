# Limitations

## Status

ThreatForge is an applied cybersecurity research prototype. It has local dataset governance, reproducible preprocessing, baseline and improved experiments, explanation artifacts, error analysis, research APIs, research dashboard pages, and report-ready figures/tables. These artifacts support a research report, but they do not make ThreatForge a production SOC, SIEM, EDR, malware sandbox, IDS, or incident-response replacement.

## Intended Interpretation

Results should be interpreted as benchmark observations from specific datasets, preprocessing choices, splits, seeds, and model configurations. A strong score on CICIDS2017 or a secondary prototype track does not prove real-world attack detection, general robustness, or operational suitability.

Use careful phrasing:

- "observed on this split"
- "benchmark result"
- "decision-support evidence"
- "requires analyst review"
- "research prototype"

Do not frame model output as proof, final attribution, or a basis for automated security decisions.

## Dataset Limitations

Public cybersecurity datasets are useful for reproducible comparison, but they are imperfect stand-ins for current enterprise environments.

- CICIDS2017 is lab-generated and older than many modern network environments.
- UNSW-NB15 and CICIDS2017 use different schemas, which makes direct feature alignment non-trivial.
- EMBER supports safe malware feature-vector research, but it is scoped to Windows PE-style features and dataset-era behavior.
- ALASKA2 and BOSSBase are large image datasets and are not equivalent to the small generated/statistical LSB examples used in the secondary stego prototype.
- Class imbalance can make accuracy look stronger than analyst usefulness.
- Feature leakage, benchmark artifacts, repeated flows, and preprocessing choices can inflate measured performance.
- Cross-dataset generalization remains limited unless explicitly run and reviewed.

## Model and Evaluation Limitations

The experiment layer compares baselines and improved models on prepared splits, but offline metrics are not operational guarantees.

- False positives can create analyst workload.
- False negatives can miss meaningful threats.
- Thresholds affect precision, recall, alert volume, and missed-threat behavior.
- Calibration may differ between datasets and environments.
- Local latency measurements may not match cloud, containerized, or high-volume deployments.
- Hyperparameters are intentionally fixed for reproducibility in the current phases; they are not fully optimized.
- Model behavior can change when feature distributions shift.

## Explainability Limitations

SHAP, LIME, coefficients, feature importance, rule explanations, and analyst summaries are attribution aids. They help show which features or rules influenced a decision, but they are not causal proof.

- Correlated features can make attributions unstable.
- Local explanations may differ across nearby samples.
- Global importance can hide class-specific or minority-case behavior.
- Analyst summaries are deterministic text generated from available evidence and should be read as decision-support context.
- Explanations must be paired with error analysis, limitations, and source data context.

## Malware Module Limitations

The malware track is secondary and safety-constrained.

- ThreatForge uses safe feature vectors, metadata, static indicators, and rule-like evidence.
- Raw malware execution is out of scope for this repository.
- Malware binaries must not be committed, redistributed, or used as routine development inputs.
- Hybrid YARA plus ML scoring depends on available metadata and threshold choices.
- EMBER-style evaluation does not represent full malware triage, sandboxing, reverse engineering, or attribution.

## Steganography Module Limitations

The steganography track is secondary and currently prototype-oriented.

- Generated/statistical LSB examples are useful for safe pipeline validation, but they should not be generalized to real image steganalysis.
- ALASKA2 and BOSSBase require additional preprocessing, compute, and evaluation before report-level claims can be made.
- CNN steganalysis is materially different from simple statistical-feature detection.
- Cover/stego source-image leakage must be prevented whenever real image datasets are used.

## Network IDS Module Limitations

Network anomaly detection is the primary research track, but the first-report result is still benchmark-specific.

- CICIDS2017 traffic may not reflect a modern enterprise network.
- Packet capture privacy and flow-generation choices affect downstream features.
- IP, timestamp, flow identifier, or dataset-specific artifacts can create leakage if not handled carefully.
- A high score on a known dataset does not imply deployment-ready IDS behavior.
- SOC usefulness depends on alert volume, false-positive burden, explanations, and workflow fit, not only aggregate metrics.

## Security and Deployment Limitations

ThreatForge should not be treated as hardened production infrastructure without additional security work.

- Secrets review is required before public deployment.
- Authentication, authorization, RLS policies, API-key handling, and token flows require dedicated security review.
- Rate limiting, abuse prevention, logging, retention, monitoring, backup, and recovery policies need production-specific configuration.
- Dependency scanning and container hardening should be completed before operational use.
- Research APIs and local artifacts expose summaries only; raw datasets and model binaries remain local/ignored.

## Research API and Dashboard Limitations

The research APIs and frontend pages are designed to expose curated summaries, not full experiment folders.

- Empty states are expected when Supabase indexing has not been run.
- Indexed summaries may lag behind local run folders.
- API responses should not expose absolute local paths, raw dataset rows, processed split files, model binaries, packet captures, archives, or private uploads.
- Dashboard charts and tables are review aids, not final report claims by themselves.

## PDF Report Limitations

Research-mode PDF exports combine detection output with optional explanation evidence.

- PDF evidence depends on available scan/report payloads and indexed research summaries.
- Missing explanation artifacts should produce a limitation notice, not a failed export.
- Report wording must remain careful and analyst-facing.
- A PDF report is not a legal, compliance, forensic, or incident-response certification.

## Result-Claiming Boundaries

Acceptable claims:

- ThreatForge produced reproducible benchmark results on selected local splits.
- The project compares baseline and improved models using shared metrics.
- The system generates decision-support explanations and error-analysis artifacts.
- The project demonstrates how research evidence can be surfaced in SOC-style reports and dashboards.

Unacceptable claims:

- Broad real-world detection coverage.
- Production readiness.
- Definitive attribution or proof of malicious activity.
- Replacement of professional SOC, EDR, SIEM, IDS, malware-analysis, or incident-response workflows.

## Known Remaining Gaps

- Additional cross-dataset validation should be reviewed before broader network claims.
- Malware threshold behavior requires careful review before report-level interpretation.
- Generated/statistical stego results need larger real-image evaluation before generalization.
- UI/PDF screenshots must be captured from real states before final publication.
- Phase 16 must integrate these limitations directly into the research report.

## Limitation Review Checklist

- Dataset source, version, and terms are documented.
- Raw and processed data remain ignored and uncommitted.
- Metrics are described as benchmark observations.
- False positives, false negatives, thresholds, and latency are discussed.
- Explanation artifacts are described as decision-support evidence.
- Malware handling remains feature/metadata-only.
- No unsupported production or real-world detection claims are made.
- Public docs avoid secrets, raw file listings, private uploads, and absolute local paths.

## Limitation-to-Mitigation Map

| Limitation | Affected phase | Mitigation |
|---|---|---|
| Dataset age and benchmark artifacts | Phases 3-8 | Dataset cards, leakage notes, error analysis, careful result wording |
| Class imbalance and threshold sensitivity | Phases 4-8 | Stratified splits, PR-AUC, FPR/FNR, threshold tradeoff tables |
| Model overfitting or split-specific behavior | Phases 5-9 | Shared configs, reproducibility wrapper, model cards, result boundaries |
| Explanation overtrust | Phases 7, 11-13 | Limitation notices, analyst summaries, quality checks |
| Raw malware mishandling | Phases 3-6, 15 | Feature-vector-only policy, safety checklist, ethics rules |
| Raw or processed artifact exposure | Phases 10-14 | API allowlists, artifact promotion script, public-doc safety checks |
| Deployment security gaps | Phases 10-13 | RLS, auth, API-key protection, explicit production-hardening requirement |
| Report overclaiming | Phases 13-16 | PDF wording rules, this limitations document, final report review |
