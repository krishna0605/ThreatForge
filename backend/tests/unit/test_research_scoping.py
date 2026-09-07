"""Research root discovery and per-user scoping of research data."""
import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from app.services import research_service

OWNER = "11111111-1111-1111-1111-111111111111"
OTHER = "22222222-2222-2222-2222-222222222222"
REPO_ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(autouse=True)
def _fresh_root(monkeypatch):
    monkeypatch.delenv("RESEARCH_ROOT", raising=False)
    research_service.repo_root.cache_clear()
    yield
    research_service.repo_root.cache_clear()


# ── repo root discovery ──────────────────────────────────────────────

def test_repo_root_env_override(monkeypatch, tmp_path):
    monkeypatch.setenv("RESEARCH_ROOT", str(tmp_path))
    assert research_service.repo_root() == tmp_path.resolve()


def test_repo_root_falls_back_to_bundle_when_no_ancestor_has_manifest(monkeypatch, tmp_path):
    fake_file = tmp_path / "app" / "app" / "services" / "research_service.py"
    fake_file.parent.mkdir(parents=True)
    bundle = tmp_path / "bundle"
    (bundle / "datasets").mkdir(parents=True)
    (bundle / "datasets" / "dataset_manifest.json").write_text('{"datasets": []}', encoding="utf-8")
    monkeypatch.setattr(research_service, "__file__", str(fake_file))
    monkeypatch.setattr(research_service, "BUNDLED_RESEARCH_ROOT", bundle)

    assert research_service.repo_root() == bundle


def test_missing_manifest_returns_empty_list(monkeypatch, tmp_path):
    monkeypatch.setenv("RESEARCH_ROOT", str(tmp_path))
    assert research_service.list_datasets({}) == []


def test_bundled_manifest_matches_source():
    source = REPO_ROOT / "datasets" / "dataset_manifest.json"
    bundled = research_service.BUNDLED_RESEARCH_ROOT / "datasets" / "dataset_manifest.json"
    if not source.exists():
        pytest.skip("source checkout not available")
    assert json.loads(bundled.read_text(encoding="utf-8")) == json.loads(source.read_text(encoding="utf-8")), (
        "backend/research_bundle is stale: copy datasets/dataset_manifest.json into it"
    )


# ── owner filter ─────────────────────────────────────────────────────

def test_owner_filter_includes_shared_and_own_rows():
    assert research_service._owner_filter(OWNER) == f"user_id.is.null,user_id.eq.{OWNER}"


@pytest.mark.parametrize("bad", [None, "", "not-a-uuid", "x,user_id.neq.null"])
def test_owner_filter_rejects_non_uuid_identities(bad):
    assert research_service._owner_filter(bad) == "user_id.is.null"


@pytest.mark.parametrize("row,user,visible", [
    ({"user_id": None}, OTHER, True),
    ({"user_id": OWNER}, OWNER, True),
    ({"user_id": OWNER}, OTHER, False),
    ({"user_id": OWNER}, None, False),
])
def test_is_visible(row, user, visible):
    assert research_service._is_visible(row, user) is visible


# ── service functions apply the scope ────────────────────────────────

def _chain(data=None, count=None):
    """A MagicMock PostgREST query whose chained calls return itself."""
    q = MagicMock()
    for name in ("select", "or_", "eq", "in_", "order", "range", "limit", "neq"):
        getattr(q, name).return_value = q
    q.execute.return_value = MagicMock(data=data or [], count=count)
    return q


def test_get_experiment_hides_other_users_rows(monkeypatch):
    monkeypatch.setattr(research_service, "_single_by", lambda table, col, value: {"id": "e1", "user_id": OWNER})
    assert research_service.get_experiment("e1", user_id=OTHER) is None


def test_list_experiments_filters_by_owner(monkeypatch):
    query = _chain(data=[], count=0)
    fake = MagicMock()
    fake.table.return_value = query
    monkeypatch.setattr(research_service, "supabase", fake)

    research_service.list_experiments({}, page=1, per_page=20, user_id=OWNER)

    query.or_.assert_called_once_with(f"user_id.is.null,user_id.eq.{OWNER}")


def test_results_only_reads_visible_experiments(monkeypatch):
    monkeypatch.setattr(research_service, "_visible_experiment_ids", lambda user_id: ["e1"])
    query = _chain(data=[])
    fake = MagicMock()
    fake.table.return_value = query
    monkeypatch.setattr(research_service, "supabase", fake)

    research_service.results({}, user_id=OWNER)

    query.in_.assert_called_once_with("experiment_id", ["e1"])


def test_results_empty_when_nothing_visible(monkeypatch):
    monkeypatch.setattr(research_service, "_visible_experiment_ids", lambda user_id: [])
    assert research_service.results({}, user_id=OTHER)["metrics"] == []


def test_explainability_none_when_nothing_visible(monkeypatch):
    monkeypatch.setattr(research_service, "_visible_experiment_ids", lambda user_id: [])
    assert research_service.explainability("s1", {}, user_id=OTHER) is None


def test_error_analysis_empty_when_nothing_visible(monkeypatch):
    monkeypatch.setattr(research_service, "_visible_experiment_ids", lambda user_id: [])
    payload = research_service.error_analysis({}, 25, user_id=OTHER)
    assert payload["errors"] == []
    assert payload["summary"]["false_positive_count"] == 0
