# Research Safety Register

## Purpose

This folder tracks the main safety and ethics risks for ThreatForge's research conversion. It complements the canonical policy documents:

- `ETHICS_AND_SAFETY.md`
- `LIMITATIONS.md`
- `datasets/SAFETY_CHECKLIST.md`

The register is intentionally lightweight. It records the risk, impact, mitigation, current status, and phase ownership so later public-release and report phases can verify that safety boundaries are still in place.

## Files

| File | Purpose |
|---|---|
| `risk_register.csv` | Track project-level research, dataset, model, privacy, and publication risks. |

## Status Values

- `mitigated_by_policy`: covered by documented rules and review requirements.
- `mitigated_by_code`: backed by implementation controls such as path allowlists or artifact filters.
- `requires_review`: needs human review before publication, demo, or report use.
- `blocked_until_later_phase`: intentionally deferred until a later phase creates the required artifact or workflow.

## Review Points

Review this register before:

- Publishing the GitHub repository.
- Sending professor-facing materials.
- Exporting screenshots or PDFs for a report.
- Promoting generated figures or tables into the final paper.
- Adding new datasets, model families, APIs, or report surfaces.
