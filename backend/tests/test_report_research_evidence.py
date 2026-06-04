import pytest

from app.services.report_research_evidence import assemble_research_evidence, unavailable_evidence
from app.services.research_service import safe_repo_relative


class _Result:
    def __init__(self, data):
        self.data = data


class _Query:
    def __init__(self, table_name):
        self.table_name = table_name

    def select(self, *args, **kwargs):
        return self

    def eq(self, *args, **kwargs):
        return self

    def single(self):
        return self

    def execute(self):
        if self.table_name == "scans":
            return _Result(
                {
                    "id": "scan-1",
                    "user_id": "12345678-1234-5678-1234-567812345678",
                    "status": "completed",
                    "threats_found": 1,
                    "duration_seconds": 3,
                    "created_at": "2026-06-08T10:00:00Z",
                    "completed_at": "2026-06-08T10:00:03Z",
                    "scan_type": "full",
                    "total_files": 1,
                    "options": {},
                }
            )
        if self.table_name == "scan_files":
            return _Result([{"filename": "sample.exe", "file_size": 2048, "entropy": 7.8}])
        if self.table_name == "findings":
            return _Result(
                [
                    {
                        "id": "finding-1",
                        "finding_type": "malware",
                        "severity": "high",
                        "title": "ML Detection: Suspicious",
                        "description": "Model marked the sample suspicious.",
                        "confidence": 0.88,
                        "remediation": "Review in a controlled environment.",
                        "details": {},
                        "rule_matches": [],
                    }
                ]
            )
        return _Result([])


class _Supabase:
    def table(self, table_name):
        return _Query(table_name)


def test_report_detail_includes_research_evidence(client, auth_headers, monkeypatch):
    from app.api import reports

    monkeypatch.setattr(reports, "supabase", _Supabase())
    monkeypatch.setattr(
        reports,
        "assemble_research_evidence",
        lambda report_id, findings, files: {
            "enabled": True,
            "source": "scan_findings",
            "prediction_label": "suspicious",
            "top_features": [{"feature": "entropy", "value": 7.8}],
            "rule_matches": [],
            "limitations": ["This explanation is decision-support evidence, not proof of malicious activity."],
        },
    )

    response = client.get("/api/reports/scan-1", headers=auth_headers)

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["research_evidence"]["enabled"] is True
    assert payload["research_evidence"]["top_features"][0]["feature"] == "entropy"


def test_unavailable_evidence_shape():
    payload = unavailable_evidence()
    assert payload["enabled"] is False
    assert payload["source"] == "unavailable"
    assert "Research explanation artifacts are not available" in payload["limitations"][0]


def test_scan_finding_fallback_builds_report_safe_evidence(monkeypatch):
    monkeypatch.setattr("app.services.report_research_evidence._indexed_model_output", lambda scan_id: None)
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

    payload = assemble_research_evidence("scan-1", findings, files)

    assert payload["enabled"] is True
    assert payload["source"] == "scan_findings"
    assert payload["task"] == "malware_feature_classification"
    assert payload["prediction_label"] == "suspicious"
    assert payload["top_features"]
    assert payload["rule_matches"][0]["rule_name"] == "SuspiciousPowerShellCredentialAccess"
    assert {row["technique_id"] for row in payload["mitre_attack"]} >= {"T1059", "T1003"}
    assert payload["artifact_references"] == []
    assert "proof of malicious activity" in " ".join(payload["limitations"])


def test_indexed_output_drops_absolute_artifact_paths(monkeypatch):
    monkeypatch.setattr(
        "app.services.report_research_evidence._indexed_model_output",
        lambda scan_id: {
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
        },
    )

    payload = assemble_research_evidence("scan-1", [], [])

    assert payload["enabled"] is True
    assert payload["source"] == "indexed_research_artifact"
    assert payload["artifact_references"] == []
    assert payload["top_features"][0]["feature"] == "flow_duration"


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
