# Ethics and Safety

## Responsible Use Disclaimer

ThreatForge is a defensive, educational, and research-only cybersecurity prototype. It is intended for authorized datasets, controlled experiments, and reviewer-facing demonstrations. It must not be used for unauthorized scanning, exploitation, credential theft, surveillance, payload delivery, persistence, evasion, offensive automation, or real-world incident response without a full security and legal review.

Detection outputs, risk scores, rules, and explanations are decision-support evidence. They are not proof of malicious activity and should not be used as the sole basis for security action.

## Intended Use

ThreatForge may be used for:

- Academic and portfolio research on explainable cybersecurity ML.
- Authorized defensive analysis in controlled environments.
- Reproducible benchmark experiments on legally obtained datasets.
- Demonstrations of SOC-style reporting, explanation summaries, and error analysis.
- Safe malware-feature and metadata experiments without handling raw malware samples.

## Not Intended For

ThreatForge is not intended for:

- Unauthorized scanning of systems, networks, users, or organizations.
- Exploitation, intrusion, persistence, evasion, payload delivery, or credential-access workflows.
- Malware execution, malware distribution, or raw malware sample hosting.
- Surveillance, doxxing, or privacy-invasive monitoring.
- Automated enforcement decisions without analyst review.
- Production SOC, SIEM, IDS, EDR, malware sandbox, forensic, or incident-response replacement.

## Authorized-Use Requirement

All scans, dataset use, demonstrations, screenshots, and report exports must be authorized. Users must have permission to analyze any uploaded file, packet capture, image, network flow, dataset, or report evidence. If authorization is unclear, the data must not be used.

## Dual-Use Risk Boundary

Cybersecurity tools can be dual-use. ThreatForge must stay on the defensive analysis side of that boundary.

Allowed:

- Defensive rule evaluation.
- Static metadata review.
- Benchmark evaluation.
- Explanation and error-analysis reporting.
- Safe synthetic examples.

Disallowed:

- Exploit instructions or payload generation.
- Guidance for bypassing detection.
- Malware execution steps.
- Raw malware download automation.
- Credential theft or persistence workflows.
- Instructions that enable unauthorized access.

## Dataset Licensing and Privacy

Datasets must be obtained from official or credible sources and used according to their terms.

- Verify license, citation, access, and redistribution rules before use.
- Do not commit raw datasets, private packet captures, processed split files, archives, or sensitive sample data.
- Do not publish private IPs, usernames, hostnames, paths, tokens, hashes tied to private samples, or identifiable organization data.
- Use aggregated metrics and curated summaries for public reports.
- If a dataset has unclear terms, mark it as deferred until terms are reviewed.

## Malware Handling Rules

Allowed malware-related inputs:

- EMBER-style feature vectors.
- Static metadata.
- Rule evidence.
- Synthetic or harmless examples.
- Controlled indicators already present in safe research artifacts.

Disallowed malware-related actions:

- Committing malware binaries.
- Executing unknown binaries.
- Adding automated raw malware downloaders.
- Publishing raw sample links or redistribution instructions.
- Adding operational malware triage steps that require unsafe handling.
- Uploading raw malware samples into public documentation, issue trackers, or GitHub history.

If raw malware must ever be studied outside this repository, it requires a dedicated isolated lab, written authorization, legal review, and a separate handling plan. That workflow remains outside ThreatForge’s tracked implementation.

## Packet Capture and Network Data Rules

Packet captures and network telemetry may contain sensitive data.

- Use public benchmark data or explicitly authorized captures only.
- Do not commit packet captures.
- Do not publish raw flow rows that reveal private environments.
- Remove or aggregate private identifiers before reporting.
- Treat source/destination identifiers, timestamps, payload-derived fields, and user/device labels as potentially sensitive.

## Steganography Dataset Rules

Steganography experiments must use legal image datasets or safe generated examples.

- Respect ALASKA2, BOSSBase, and other dataset access terms.
- Do not redistribute large image datasets unless terms explicitly allow it.
- Keep generated image/tensor artifacts local unless intentionally selected and reviewed.
- Prevent source-image leakage when creating train/validation/test splits.

## Model and Explanation Safety

Model outputs and explanations must be presented carefully.

Preferred wording:

- "marked suspicious"
- "increased the risk score"
- "decision-support evidence"
- "recommended for analyst review"
- "not proof of malicious activity"

Avoid wording that treats a model output as certain, complete, or operationally final. Explanations should identify influential features or rules without implying causality or attribution.

## API, Dashboard, and PDF Reporting Safety

Research APIs, frontend research pages, and PDF reports may expose:

- Summarized metrics.
- Model names and stages.
- Dataset IDs and task names.
- Curated top features.
- Rule matches.
- Analyst summaries.
- Repo-relative references to selected report artifacts.

They must not expose:

- Raw datasets.
- Processed split files.
- Model binaries.
- Packet captures.
- Malware samples.
- Archives.
- Secrets, tokens, keys, or credentials.
- Absolute local paths.
- Private uploaded sample identifiers.

## Publication and Demonstration Rules

Before professor sharing, demo recording, public release, or report export:

- Confirm screenshots do not expose secrets or private paths.
- Confirm result wording uses benchmark-specific language.
- Confirm malware and stego tracks are labeled as secondary/prototype where appropriate.
- Confirm all promoted figures and tables are reviewed.
- Confirm no exploit workflow, unsafe sample handling detail, or private dataset content is included.
- Confirm citations and dataset terms are respected.

## Secrets and Sensitive Data Rules

- Do not commit `.env` files, service keys, API tokens, database URLs, Supabase service-role keys, OAuth secrets, private SSH keys, or cloud credentials.
- Rotate any secret that may have been exposed.
- Keep test fixtures synthetic or anonymized.
- Avoid screenshots that show account identifiers, tokens, private filenames, or private upload metadata.

## Accidental Unsafe Data Response

If unsafe data is discovered in the repository, generated artifacts, screenshots, or docs:

1. Stop publishing or sharing the affected artifact.
2. Remove the unsafe file from the working tree.
3. Check Git history and staged files.
4. Rotate any exposed secret.
5. Replace screenshots or tables with sanitized versions.
6. Record the issue in the safety register if it affects the research release.

## Safety Review Checklist

- Work is defensive, educational, and authorized.
- Dataset terms and citations are documented.
- No raw malware, packet captures, processed split files, model binaries, archives, or secrets are committed.
- Malware work uses safe feature vectors, metadata, static indicators, or synthetic examples only.
- Public docs and reports avoid unsafe operational instructions.
- Results are described as benchmark observations.
- Explanations are described as decision-support evidence.
- PDF/report exports include limitation warnings.
- Dashboard/API responses avoid absolute local paths and raw artifact exposure.
- Professor/public materials have been reviewed for privacy and overclaiming.
