import json

from app.core.config import settings


def _headers():
    return {settings.API_KEY_NAME: settings.ML_API_KEY}


def _make_run(root, run_id="run_003"):
    run_dir = root / "experiments" / "runs" / run_id
    run_dir.mkdir(parents=True)
    (run_dir / "config.json").write_text(json.dumps({"processed_dir": "datasets/processed/cicids2017"}), encoding="utf-8")
    (run_dir / "run_metadata.json").write_text(json.dumps({"processed_dir": "datasets/processed/cicids2017"}), encoding="utf-8")
    (run_dir / "predictions_test.parquet").write_bytes(b"placeholder")
    (run_dir / "metrics.json").write_text(json.dumps({
        "experiment_id": "network_xgboost_cicids2017",
        "dataset_id": "cicids2017",
        "task": "network_anomaly_detection",
        "models": {"xgboost_classifier": {"status": "ok"}},
    }), encoding="utf-8")
    return run_dir


def test_research_explain_rejects_path_traversal(client, tmp_path, monkeypatch):
    monkeypatch.setenv("THREATFORGE_REPO_ROOT", str(tmp_path))
    response = client.post(
        "/research/explain",
        json={"run_dir": "../outside", "model": "xgboost_classifier"},
        headers=_headers(),
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "unsafe_research_path"


def test_research_explain_rejects_resolved_configs(client, tmp_path, monkeypatch):
    monkeypatch.setenv("THREATFORGE_REPO_ROOT", str(tmp_path))
    run_dir = tmp_path / "experiments" / "runs" / "_resolved_configs"
    run_dir.mkdir(parents=True)
    response = client.post(
        "/research/explain",
        json={"run_dir": "experiments/runs/_resolved_configs", "model": "xgboost_classifier"},
        headers=_headers(),
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "unsafe_research_path"


def test_research_explain_returns_404_for_missing_run(client, tmp_path, monkeypatch):
    monkeypatch.setenv("THREATFORGE_REPO_ROOT", str(tmp_path))
    response = client.post(
        "/research/explain",
        json={"run_dir": "experiments/runs/missing", "model": "xgboost_classifier"},
        headers=_headers(),
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "research_run_not_found"


def test_research_explain_calls_phase7_service(client, tmp_path, monkeypatch):
    monkeypatch.setenv("THREATFORGE_REPO_ROOT", str(tmp_path))
    run_dir = _make_run(tmp_path)

    def fake_explain_run(path, model_name, sample_count=20, top_k=5):
        output = path / "explanations"
        output.mkdir()
        (output / "explanation_summary.json").write_text("{}", encoding="utf-8")
        (output / "explanation_quality.json").write_text("{}", encoding="utf-8")
        assert path == run_dir.resolve()
        assert model_name == "xgboost_classifier"
        assert sample_count == 3
        assert top_k == 2
        return output

    monkeypatch.setattr("app.api.research._run_explanation", fake_explain_run)
    response = client.post(
        "/research/explain",
        json={
            "run_dir": "experiments/runs/run_003",
            "model": "xgboost_classifier",
            "sample_count": 3,
            "top_k": 2,
        },
        headers=_headers(),
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["explanations_path"] == "experiments/runs/run_003/explanations"
