import pytest

from app.services import report_research_evidence, scan_results
from app.services.report_research_evidence import assemble_research_evidence, unavailable_evidence
from app.services.research_service import safe_repo_relative
from tests.conftest import TEST_USER_ID
from tests.fake_supabase import FakeSupabase


@pytest.fixture(autouse=True)
def database(monkeypatch):
    fake = FakeSupabase(
        scans=[{
            "id": "scan-1", "user_id": TEST_USER_ID, "status": "completed", "threats_found": 1,
            "duration_seconds": 3, "created_at": "2026-06-08T10:00:00Z", "options": {}, "score": 62,
            "verdict": "suspicious",
        }],
        scan_files=[{"scan_id": "scan-1", "filename": "sample.exe", "file_size": 2048, "entropy": 7.8}],
        findings=[{
            "id": "finding-1", "scan_id": "scan-1", "finding_type": "ml_detection", "severity": "high",
            "title": "Looks like malware", "description": "The model marked the sample.", "confidence": 0.88,
        }],
    )
    for module in (scan_results, report_research_evidence):
        monkeypatch.setattr(module, "supabase", fake)
    return fake


def test_report_detail_includes_research_evidence(client, auth_headers):
    response = client.get("/api/reports/scan-1", headers=auth_headers)

    assert response.status_code == 200
    evidence = response.get_json()["research_evidence"]
    assert evidence["enabled"] is True
    assert (evidence["risk_score"], evidence["prediction_label"]) == (0.62, "suspicious")
    assert "entropy" in str(evidence["top_features"])


@pytest.mark.parametrize("score,label", [(0, "review"), (29, "review"), (30, "suspicious"), (100, "suspicious")])
def test_evidence_agrees_with_the_verdict(score, label):
    findings = [{"severity": "low", "finding_type": "strings", "title": "Text"}]
    evidence = assemble_research_evidence(None, findings, [], score)
    assert (evidence["risk_score"], evidence["prediction_label"]) == (score / 100, label)


def test_unavailable_evidence_shape():
    payload = unavailable_evidence()
    assert payload["enabled"] is False
    assert payload["source"] == "unavailable"
    assert "Research explanation artifacts are not available" in payload["limitations"][0]


def test_scan_finding_fallback_builds_report_safe_evidence():
    findings = [
        {
            "id": "finding-1",
            "finding_type": "yara",
            "severity": "high",
            "title": "YARA match: Suspicious PowerShell credential rule",
            "description": "PowerShell string and credential keywords were found.",
            "confidence": 0.9,
            "details": {
                "match": {
                    "rule_name": "SuspiciousPowerShellCredentialAccess",
                    "matched_strings": ["powershell", "credential"],
                }
            },
            "rule_matches": [
                {
                    "rule_name": "SuspiciousPowerShellCredentialAccess",
                    "matched_strings": ["powershell", "credential"],
                }
            ],
        },
        {
            "id": "finding-2",
            "finding_type": "pe_header",
            "severity": "medium",
            "title": "Suspicious API imports detected",
            "description": "Potentially dangerous imports were found.",
            "confidence": 0.65,
            "details": {"suspicious_apis": ["VirtualAlloc", "WriteProcessMemory"]},
        },
    ]
    files = [{"filename": "sample.exe", "entropy": 7.7}]

    payload = assemble_research_evidence(None, findings, files)

    assert payload["enabled"] is True
    assert payload["source"] == "scan_findings"
    assert payload["task"] == "malware_feature_classification"
    assert payload["prediction_label"] == "suspicious"
    assert payload["top_features"]
    assert payload["rule_matches"][0]["rule_name"] == "SuspiciousPowerShellCredentialAccess"
    assert {row["technique_id"] for row in payload["mitre_attack"]} >= {"T1059", "T1003"}
    assert payload["artifact_references"] == []
    assert "proof of malicious activity" in " ".join(payload["limitations"])


def test_indexed_output_drops_absolute_artifact_paths():
    indexed = {
        "task": "network_anomaly_detection",
        "dataset_id": "cicids2017",
        "model_name": "xgboost_classifier",
        "prediction": 1,
        "prediction_label": "suspicious",
        "confidence": 0.91,
        "risk_score": 0.87,
        "top_features": [{"feature": "flow_duration", "value": 123, "impact": 0.2, "direction": "increases_risk"}],
        "rule_matches": [],
        "artifact_path": "C:/outside/raw/file.parquet",
        "explanation": {
            "analyst_explanation": "Flow features increased the risk score.",
            "recommended_action": "Review the related flow context.",
            "limitations": ["Not proof."],
        },
        "research_experiments": {"task": "network_anomaly_detection", "dataset_id": "cicids2017"},
        "model_versions": {"model_stage": "phase_6_improved"},
    }

    payload = assemble_research_evidence(indexed, [], [])

    assert payload["enabled"] is True
    assert payload["source"] == "indexed_research_artifact"
    assert payload["artifact_references"] == []
    assert payload["top_features"][0]["feature"] == "flow_duration"


def techniques(*findings):
    evidence = assemble_research_evidence(None, [{"severity": "high", **finding} for finding in findings], [], 60)
    return [row["technique_id"] for row in evidence["mitre_attack"]]


def test_field_names_do_not_count_as_evidence():
    details = {"strings": {"registry_keys": [], "commands": [], "urls": ["https://example.test"]}}
    text = {"title": "Suspicious strings found (1)", "description": "URLs, IPs, registry keys", "details": details}
    assert techniques(text, {"title": "Odd", "details": {"network_analysis": {"suspicious_dns": []}}}) == []


def test_short_words_need_to_stand_alone():
    assert techniques({"title": "Rule matched: abc2def", "description": "x"}) == []
    assert techniques({"title": "Rule matched: C2_beacon", "description": "x"}) == ["T1071"]


def test_techniques_come_from_what_was_found():
    commands = {"title": "Commands", "details": {"strings": {"commands": ["powershell"]}}}
    assert techniques(commands) == ["T1059"]
    assert techniques({"title": "Port scan from 203.0.113.66"}) == ["T1046"]
    assert techniques({"title": "Can put code into other programs"}) == ["T1055"]


@pytest.mark.parametrize("path, shown", [
    ("experiments/runs/example/metrics.json", "experiments/runs/example/metrics.json"),
    ("C:/outside/raw/file.parquet", None),
    ("C:\\outside\\raw\\file.parquet", None),
    ("/home/someone/file.parquet", None),
    ("../outside/file.parquet", None),
    ("", None),
])
def test_only_paths_inside_the_project_are_shown(path, shown):
    assert safe_repo_relative(path) == shown
