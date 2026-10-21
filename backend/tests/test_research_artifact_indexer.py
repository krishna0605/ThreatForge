import json
from pathlib import Path

import pytest


class _Result:
    def __init__(self, data=None, count=0):
        self.data = data or []
        self.count = count


class _FakeQuery:
    def __init__(self, db, table):
        self.db = db
        self.table = table
        self.payload = None

    def upsert(self, payload, on_conflict=None):
        self.payload = payload
        return self

    def select(self, *args, **kwargs):
        return self

    def eq(self, *args, **kwargs):
        return self

    def limit(self, *args, **kwargs):
        return self

    def execute(self):
        if self.payload is not None:
            row = dict(self.payload)
            row.setdefault("id", f"{self.table}-id-{len(self.db.rows[self.table]) + 1}")
            self.db.rows[self.table].append(row)
            return _Result([row])
        return _Result([])


class _FakeSupabase:
    def __init__(self):
        self.rows = {"research_experiments": [], "model_versions": [], "model_outputs": []}

    def table(self, name):
        return _FakeQuery(self, name)


def _write_json(path: Path, payload: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_artifact_indexer_ignores_resolved_configs_and_indexes_summary_files(tmp_path, monkeypatch):
    from app.services import research_artifact_indexer as indexer

    monkeypatch.setattr(indexer, "repo_root", lambda: tmp_path)
    fake = _FakeSupabase()
    monkeypatch.setattr(indexer, "supabase", fake)

    (tmp_path / "experiments" / "runs" / "_resolved_configs").mkdir(parents=True)
    run_dir = tmp_path / "experiments" / "runs" / "network_xgboost_run"
    _write_json(
        run_dir / "metrics.json",
        {
            "experiment_id": "network_xgboost_cicids2017",
            "dataset_id": "cicids2017",
            "task": "network_anomaly_detection",
            "seed": 42,
            "model_stage": "phase_6_improved",
            "models": {
                "xgboost_classifier": {
                    "status": "ok",
                    "accuracy": 0.9,
                    "model_family": "improved",
                    "model_stage": "phase_6_improved",
                    "model_type": "xgboost",
                    "hyperparameters": {"n_estimators": 10},
                }
            },
        },
    )
    _write_json(
        run_dir / "run_metadata.json",
        {
            "experiment_id": "network_xgboost_cicids2017",
            "dataset_id": "cicids2017",
            "task": "network_anomaly_detection",
            "processed_dir": "datasets/processed/cicids2017",
        },
    )
    _write_json(
        run_dir / "explanations" / "samples" / "xgboost_classifier_test-000001.json",
        {
            "sample_id": "test-000001",
            "task": "network_anomaly_detection",
            "dataset": "cicids2017",
            "model": "xgboost_classifier",
            "prediction": 1,
            "confidence": 0.91,
            "risk_score": 0.91,
            "top_features": [],
            "rule_matches": [],
        },
    )

    result = indexer.index_research_artifacts()

    assert result.runs_seen == 1
    assert result.experiments_indexed == 1
    assert result.models_indexed == 1
    assert result.outputs_indexed == 1
    assert fake.rows["research_experiments"][0]["run_id"] == "network_xgboost_run"


def test_artifact_indexer_refuses_paths_outside_repo(tmp_path):
    from app.services import research_artifact_indexer as indexer

    outside = tmp_path.parent / "outside.json"
    outside.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError):
        indexer._safe_dir(tmp_path, outside)


def test_artifact_indexer_refuses_raw_processed_and_model_binary_paths(tmp_path):
    from app.services import research_artifact_indexer as indexer

    raw_file = tmp_path / "datasets" / "raw" / "cicids2017" / "sample.json"
    raw_file.parent.mkdir(parents=True)
    raw_file.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError):
        indexer._allowed_file(tmp_path, raw_file)

    model_file = tmp_path / "experiments" / "runs" / "run" / "models" / "model.joblib"
    model_file.parent.mkdir(parents=True)
    model_file.write_text("binary", encoding="utf-8")
    with pytest.raises(ValueError):
        indexer._allowed_file(tmp_path, model_file)


def test_missing_numbers_do_not_stop_a_run(tmp_path):
    from app.services import research_artifact_indexer as indexer

    path = tmp_path / "metrics.json"
    path.write_text('{"f1": 0.9, "roc_auc": NaN, "best": [Infinity, 1]}', encoding="utf-8")
    assert indexer._read_json(path) == {"f1": 0.9, "roc_auc": None, "best": [None, 1]}
    assert indexer._json_or_list('[NaN]') == [None]
    assert indexer._float("nan") is None
