import json
from pathlib import Path


def test_research_endpoints_require_jwt(client):
    response = client.get('/api/research/overview')
    assert response.status_code == 401


def test_research_overview_returns_pending_state(client, auth_headers, monkeypatch):
    from app.services import research_service

    monkeypatch.setattr(
        research_service,
        "overview",
        lambda user_id=None: {
            "title": "ThreatForge Research",
            "primary_task": "network_anomaly_detection",
            "summary": "Pending indexed runs.",
            "research_questions": [],
            "counts": {"datasets": 6, "experiments": 0, "models": 0, "sample_outputs": 0},
            "latest_experiment": None,
            "artifact_status": {
                "datasets_documented": True,
                "experiments_indexed": False,
                "results_available": False,
                "explanations_available": False,
                "error_analysis_available": False,
            },
        },
    )

    response = client.get('/api/research/overview', headers=auth_headers)
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["counts"]["experiments"] == 0
    assert payload["artifact_status"]["datasets_documented"] is True


def test_research_datasets_do_not_expose_absolute_paths(client, auth_headers, monkeypatch):
    from app.services import research_service

    monkeypatch.setattr(
        research_service,
        "list_datasets",
        lambda filters: [
            {
                "dataset_id": "cicids2017",
                "name": "CICIDS2017",
                "priority": "primary",
                "task": "network_anomaly_detection",
                "status": "planned",
                "source_url": "https://example.test",
                "raw_path": "datasets/raw/cicids2017/",
                "processed_path": "datasets/processed/cicids2017/",
                "contains_malware_binaries": False,
                "safe_to_handle_on_dev_machine": True,
                "card_path": "datasets/cards/cicids2017.md",
                "notes": "Primary benchmark.",
            }
        ],
    )

    response = client.get('/api/research/datasets', headers=auth_headers)
    assert response.status_code == 200
    dataset = response.get_json()["datasets"][0]
    assert dataset["raw_path"] == "datasets/raw/cicids2017/"
    assert not Path(dataset["raw_path"]).is_absolute()


def test_research_experiments_pagination_shape(client, auth_headers, monkeypatch):
    from app.services import research_service

    monkeypatch.setattr(
        research_service,
        "list_experiments",
        lambda filters, page, per_page, user_id=None: {
            "experiments": [],
            "pagination": {"page": page, "per_page": per_page, "total": 0, "pages": 0},
        },
    )

    response = client.get('/api/research/experiments?page=2&per_page=5', headers=auth_headers)
    assert response.status_code == 200
    assert response.get_json()["pagination"] == {"page": 2, "per_page": 5, "total": 0, "pages": 0}


def test_research_experiment_detail_404(client, auth_headers, monkeypatch):
    from app.services import research_service

    monkeypatch.setattr(research_service, "get_experiment", lambda identifier, user_id=None: None)
    response = client.get('/api/research/experiments/missing', headers=auth_headers)
    assert response.status_code == 404
    assert response.get_json()["code"] == "research_experiment_not_found"


def test_research_results_flattened_shape(client, auth_headers, monkeypatch):
    from app.services import research_service

    monkeypatch.setattr(
        research_service,
        "results",
        lambda filters, user_id=None: {
            "filters": filters,
            "metrics": [
                {
                    "experiment_id": "network_xgboost_cicids2017",
                    "run_id": "run-1",
                    "model_name": "xgboost_classifier",
                    "accuracy": 0.9,
                    "precision": 0.8,
                    "recall": 0.7,
                    "f1": 0.75,
                    "roc_auc": None,
                    "pr_auc": None,
                    "false_positive_rate": 0.1,
                    "false_negative_rate": 0.2,
                    "latency_ms_per_sample": 1.0,
                }
            ],
            "limitations": [],
        },
    )

    response = client.get('/api/research/results?model=xgboost_classifier', headers=auth_headers)
    assert response.status_code == 200
    assert response.get_json()["metrics"][0]["model_name"] == "xgboost_classifier"


def test_research_explainability_returns_indexed_fields(client, auth_headers, monkeypatch):
    from app.services import research_service

    monkeypatch.setattr(
        research_service,
        "explainability",
        lambda sample_id, filters, user_id=None: {
            "sample_id": sample_id,
            "model": "xgboost_classifier",
            "dataset_id": "cicids2017",
            "prediction": 1,
            "confidence": 0.91,
            "risk_score": 0.91,
            "top_features": [],
            "rule_matches": [],
            "analyst_explanation": "Review this sample.",
            "recommended_action": "Inspect related flow context.",
            "limitations": ["Not proof of malicious activity."],
        },
    )

    response = client.get('/api/research/explainability/test-000001', headers=auth_headers)
    assert response.status_code == 200
    assert response.get_json()["sample_id"] == "test-000001"


def test_research_error_analysis_returns_summary(client, auth_headers, monkeypatch):
    from app.services import research_service

    monkeypatch.setattr(
        research_service,
        "error_analysis",
        lambda filters, limit, user_id=None: {
            "summary": {
                "false_positive_count": 1,
                "false_negative_count": 0,
                "high_confidence_error_count": 0,
                "case_study_count": 0,
            },
            "errors": [],
            "threshold_tradeoffs": [],
            "limitations": [],
        },
    )

    response = client.get('/api/research/error-analysis?limit=5', headers=auth_headers)
    assert response.status_code == 200
    assert response.get_json()["summary"]["false_positive_count"] == 1


def test_samples_of_several_runs_are_listed_once(monkeypatch):
    from app.services import research_service
    from tests.fake_supabase import FakeSupabase

    def output(sample, error_type=None, run='a', reasons=()):
        return {'sample_id': sample, 'error_type': error_type, 'experiment_id': run, 'model_name': 'm',
                'dataset_id': 'd', 'prediction_label': None, 'confidence': 0.9, 'top_features': list(reasons)}

    database = FakeSupabase(result_columns=False, model_outputs=[
        output('one', 'case_study'), output('one', reasons=['port']), output('one', run='b'), output('hidden', run='c'),
        output('two', 'false_negative'), output('two', 'false_negative', run='b'),
    ])
    monkeypatch.setattr(research_service, 'supabase', database)
    monkeypatch.setattr(research_service, '_visible_experiment_ids', lambda user_id: ['a', 'b'])
    assert [row['sample_id'] for row in research_service.explained_samples()['samples']] == ['one']
    assert research_service.explainability('one', {})['top_features'] == ['port']
    missed = research_service.error_analysis({'error_type': 'false_negative'}, 10)
    assert [row['sample_id'] for row in missed['errors']] == ['two']
    assert missed['summary']['false_negative_count'] == 1


def test_migration_contains_required_research_tables_and_rls():
    sql = Path('supabase/migrations/0002_research_artifacts.sql').read_text(encoding='utf-8')
    assert 'CREATE TABLE IF NOT EXISTS public.research_experiments' in sql
    assert 'CREATE TABLE IF NOT EXISTS public.model_versions' in sql
    assert 'CREATE TABLE IF NOT EXISTS public.model_outputs' in sql
    assert 'ENABLE ROW LEVEL SECURITY' in sql
    assert 'GRANT SELECT ON public.research_experiments TO authenticated' in sql
