"""Assemble report-safe research evidence for scan and report exports."""
from __future__ import annotations

import re
from typing import Any

from ..supabase_client import supabase
from .research_service import safe_repo_relative
from .verdict import RANGES, score_findings


LIMITATION = "This explanation is decision-support evidence, not proof of malicious activity."
SUSPICIOUS_FROM = RANGES["medium"][0] / 100
UNAVAILABLE_LIMITATION = "Research explanation artifacts are not available for this scan."


def unavailable_evidence() -> dict[str, Any]:
    return {
        "enabled": False,
        "source": "unavailable",
        "limitations": [UNAVAILABLE_LIMITATION],
    }


def assemble_research_evidence(
    indexed: dict[str, Any] | None = None,
    findings: list[dict[str, Any]] | None = None,
    files: list[dict[str, Any]] | None = None,
    score: int | None = None,
) -> dict[str, Any]:
    """Return a small report-safe explanation payload.

    What the research pipeline stored comes first, then the ordinary scan
    findings. It never reads raw datasets, parquet
    files, model artifacts, or absolute local paths.
    """
    if indexed:
        return _from_indexed_output(indexed)

    return _from_scan_findings(findings or [], files or [], score)


def indexed_model_output(scan_id: str) -> dict[str, Any] | None:
    """What the research pipeline stored about this scan, if anything."""
    try:
        result = (
            supabase.table("model_outputs")
            .select(
                "*, model_versions(model_stage, model_family), "
                "research_experiments(run_id, experiment_id, task, dataset_id)"
            )
            .eq("scan_id", scan_id)
            .order("confidence", desc=True)
            .limit(1)
            .execute()
        )
    except Exception:
        return None

    rows = result.data or []
    return rows[0] if rows else None


def _from_indexed_output(row: dict[str, Any]) -> dict[str, Any]:
    experiment = row.get("research_experiments") or {}
    model_version = row.get("model_versions") or {}
    explanation = row.get("explanation") or {}
    artifact_path = safe_repo_relative(row.get("artifact_path"))
    references = [artifact_path] if artifact_path else []

    return {
        "enabled": True,
        "source": "indexed_research_artifact",
        "task": row.get("task") or experiment.get("task"),
        "dataset_id": row.get("dataset_id") or experiment.get("dataset_id"),
        "model_name": row.get("model_name"),
        "model_stage": model_version.get("model_stage"),
        "prediction": row.get("prediction"),
        "prediction_label": row.get("prediction_label"),
        "risk_score": row.get("risk_score"),
        "confidence": row.get("confidence"),
        "top_features": _clean_feature_rows(row.get("top_features") or []),
        "rule_matches": _clean_rule_rows(row.get("rule_matches") or []),
        "analyst_explanation": explanation.get("analyst_explanation")
        or "The model output includes indexed research evidence for analyst review.",
        "recommended_action": explanation.get("recommended_action")
        or "Review the related sample context before making an operational decision.",
        "mitre_attack": _mitre_from_text(
            " ".join(
                str(value)
                for value in [
                    row.get("prediction_label"),
                    explanation.get("analyst_explanation"),
                    explanation.get("recommended_action"),
                ]
                if value
            )
        ),
        "limitations": _limitations(explanation.get("limitations")),
        "artifact_references": references,
    }


def _from_scan_findings(
    findings: list[dict[str, Any]], files: list[dict[str, Any]], score: int | None = None,
) -> dict[str, Any]:
    if not findings:
        return unavailable_evidence()

    ranked = sorted(
        findings,
        key=lambda row: (_severity_weight(row.get("severity")), row.get("confidence") or 0),
        reverse=True,
    )
    primary = ranked[0]
    confidence = _float(primary.get("confidence"))
    # The stored score of the scan, so that the evidence never disagrees with the verdict
    risk_score = (score_findings(ranked) if score is None else score) / 100
    task = _infer_task(ranked)
    rule_matches = _rule_matches_from_findings(ranked)
    text = " ".join(_words_of(finding) for finding in ranked)

    return {
        "enabled": True,
        "source": "scan_findings",
        "task": task,
        "dataset_id": None,
        "model_name": "runtime_scan_evidence",
        "model_stage": "runtime_report_evidence",
        "prediction": 1 if risk_score >= SUSPICIOUS_FROM else 0,
        "prediction_label": "suspicious" if risk_score >= SUSPICIOUS_FROM else "review",
        "risk_score": risk_score,
        "confidence": confidence,
        "top_features": _features_from_findings(ranked, files),
        "rule_matches": rule_matches,
        "analyst_explanation": _analyst_summary(primary, risk_score),
        "recommended_action": _recommended_action(task, risk_score, bool(rule_matches)),
        "mitre_attack": _mitre_from_text(text),
        "limitations": [LIMITATION, "Runtime scan evidence may be incomplete without indexed Phase 7 explanations."],
        "artifact_references": [],
    }


def _features_from_findings(findings: list[dict[str, Any]], files: list[dict[str, Any]]) -> list[dict[str, Any]]:
    features: list[dict[str, Any]] = []
    first_file = files[0] if files else {}
    if first_file.get("entropy") is not None:
        features.append(
            {
                "feature": "file_entropy",
                "value": first_file.get("entropy"),
                "impact": round(min(float(first_file.get("entropy") or 0) / 8.0, 1.0), 3),
                "direction": "increases_risk" if float(first_file.get("entropy") or 0) > 7 else "context",
                "method": "runtime_file_metadata",
            }
        )

    for finding in findings:
        details = finding.get("details") or {}
        if isinstance(details, dict):
            if details.get("entropy") is not None:
                features.append(_feature("entropy", details.get("entropy"), finding, "runtime_entropy"))
            if details.get("suspicious_apis"):
                features.append(
                    _feature(
                        "suspicious_import_count",
                        len(details.get("suspicious_apis") or []),
                        finding,
                        "runtime_pe_metadata",
                    )
                )
            section = details.get("section")
            if isinstance(section, dict) and section.get("entropy") is not None:
                features.append(_feature(
                    f"section_entropy:{section.get('name', 'unknown')}",
                    section.get("entropy"), finding, "runtime_pe_metadata",
                ))
            strings = details.get("strings")
            if isinstance(strings, dict):
                features.append(
                    _feature(
                        "suspicious_string_count",
                        len(strings.get("suspicious_strings") or []),
                        finding,
                        "runtime_string_metadata",
                    )
                )
            ml_response = details.get("ml_response")
            if isinstance(ml_response, dict):
                for name, value in (ml_response.get("features") or {}).items():
                    if len(features) >= 8:
                        break
                    features.append(_feature(str(name), value, finding, "runtime_ml_response"))
        if len(features) >= 8:
            break

    if not features:
        features = [
            _feature(finding.get("finding_type") or "finding", finding.get("title"), finding, "runtime_finding")
        ]
    return _clean_feature_rows(features[:8])


def _feature(name: str, value: Any, finding: dict[str, Any], method: str) -> dict[str, Any]:
    return {
        "feature": name,
        "value": value,
        "impact": round(
            (_float(finding.get("confidence")) or 0.5) * (_severity_weight(finding.get("severity")) / 4), 3
        ),
        "direction": "increases_risk",
        "method": method,
    }


def _rule_matches_from_findings(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for finding in findings:
        for match in finding.get("rule_matches") or []:
            rows.append(
                {
                    "rule_name": match.get("rule_name") or finding.get("title"),
                    "severity": finding.get("severity"),
                    "matched_evidence": match.get("matched_strings") or [],
                    "category": finding.get("finding_type"),
                }
            )
        details = finding.get("details") or {}
        match = details.get("match") if isinstance(details, dict) else None
        if isinstance(match, dict):
            rows.append(
                {
                    "rule_name": match.get("rule_name") or finding.get("title"),
                    "severity": finding.get("severity"),
                    "matched_evidence": match.get("matched_strings") or [],
                    "category": finding.get("finding_type"),
                }
            )
    return _clean_rule_rows(rows[:10])


def _clean_feature_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cleaned = []
    for row in rows:
        cleaned.append(
            {
                "feature": str(row.get("feature") or "unknown"),
                "value": row.get("value"),
                "impact": _float(row.get("impact")),
                "direction": row.get("direction") or "context",
                "method": row.get("method") or "report_evidence",
            }
        )
    return cleaned


def _clean_rule_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cleaned = []
    for row in rows:
        cleaned.append(
            {
                "rule_name": row.get("rule_name") or row.get("name") or "Unnamed rule",
                "severity": row.get("severity"),
                "matched_evidence": row.get("matched_evidence") or row.get("matched_strings") or [],
                "category": row.get("category") or row.get("rule_category"),
            }
        )
    return cleaned


def _words_of(finding: dict[str, Any]) -> str:
    """What a finding says, without the names of its fields. Those would match every file alike."""
    details = finding.get("details")
    details = details if isinstance(details, dict) else {}
    match = details.get("match") if isinstance(details.get("match"), dict) else {}
    strings = details.get("strings") if isinstance(details.get("strings"), dict) else {}
    words = [match.get("rule_name"), match.get("description"), *(strings.get("commands") or [])]
    if not strings:
        # The sentence about text inside a file is the same for all of them.
        words += [finding.get("title"), finding.get("description")]
    return " ".join(str(word) for word in words if word)


def _mitre_from_text(text: str) -> list[dict[str, str]]:
    lowered = text.lower()
    mappings = [
        ("powershell", "T1059", "Command and Scripting Interpreter", "Execution"),
        ("cmd.exe", "T1059", "Command and Scripting Interpreter", "Execution"),
        ("credential", "T1003", "OS Credential Dumping", "Credential Access"),
        ("mimikatz", "T1003", "OS Credential Dumping", "Credential Access"),
        ("lsass", "T1003", "OS Credential Dumping", "Credential Access"),
        ("dns", "T1071", "Application Layer Protocol", "Command and Control"),
        ("command-and-control", "T1071", "Application Layer Protocol", "Command and Control"),
        ("c2", "T1071", "Application Layer Protocol", "Command and Control"),
        ("registry", "T1112", "Modify Registry", "Defense Evasion"),
        ("packed", "T1027", "Obfuscated Files or Information", "Defense Evasion"),
        ("upx", "T1027", "Obfuscated Files or Information", "Defense Evasion"),
        ("put code into other programs", "T1055", "Process Injection", "Defense Evasion"),
        ("hidden in the colors", "T1027.003", "Steganography", "Defense Evasion"),
        ("port scan", "T1046", "Network Service Discovery", "Discovery"),
        ("password guessing", "T1110", "Brute Force", "Credential Access"),
        ("flood of traffic", "T1498", "Network Denial of Service", "Impact"),
    ]
    seen = set()
    result = []
    for token, technique_id, technique_name, tactic in mappings:
        # Short words also appear by chance inside longer ones.
        named = re.search(rf"(?<![a-z0-9]){token}(?![a-z])", lowered) if len(token) < 4 else token in lowered
        if named and technique_id not in seen:
            seen.add(technique_id)
            result.append(
                {
                    "technique_id": technique_id,
                    "technique_name": technique_name,
                    "tactic": tactic,
                    "source": "rule_or_finding_text",
                }
            )
    return result


def _analyst_summary(primary: dict[str, Any], risk_score: float) -> str:
    title = primary.get("title") or "one or more scan findings"
    return (
        f"The report marked this sample for analyst review because {title} "
        f"increased the risk score to {risk_score:.2f}."
    )


def _recommended_action(task: str, risk_score: float, has_rules: bool) -> str:
    if task == "network_anomaly_detection":
        return "Review the related flow context, source, destination, and timing before escalation."
    if has_rules:
        return "Review matched rule evidence and validate the sample in a controlled analysis environment."
    if risk_score >= 0.75:
        return "Prioritize analyst review and avoid executing the sample outside a controlled environment."
    return "Review supporting indicators and compare them with normal activity for this environment."


def _infer_task(findings: list[dict[str, Any]]) -> str:
    types = {row.get("finding_type") for row in findings}
    if "network" in types:
        return "network_anomaly_detection"
    if "steganography" in types:
        return "steganography_detection"
    return "malware_feature_classification"


def _severity_weight(severity: str | None) -> int:
    return {"critical": 4, "high": 3, "medium": 2, "low": 1, "info": 1}.get((severity or "info").lower(), 1)


def _float(value: Any) -> float | None:
    try:
        if value is None:
            return None
        return round(float(value), 4)
    except (TypeError, ValueError):
        return None


def _limitations(values: Any) -> list[str]:
    if isinstance(values, list):
        cleaned = [str(value) for value in values if value]
    elif values:
        cleaned = [str(values)]
    else:
        cleaned = []
    if LIMITATION not in cleaned:
        cleaned.append(LIMITATION)
    return cleaned
