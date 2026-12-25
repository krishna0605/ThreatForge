"""Stored scans give the same answer everywhere, with or without the newer columns."""
import pytest
from postgrest.exceptions import APIError

from app.services import scan_results
from tests.fake_supabase import FakeSupabase, Query

RESULT = {
    'kind': 'program', 'kind_label': 'Program', 'score': 46, 'verdict': 'suspicious', 'complete': False,
    'checks': [{'id': 'malware', 'state': 'failed', 'can_retry': True}], 'findings': [], 'metadata': {},
}


@pytest.fixture(params=[True, False], ids=['new columns', 'older database'])
def database(request, monkeypatch):
    fake = FakeSupabase(result_columns=request.param, scans=[{'id': 'scan-1', 'status': 'completed'}])
    monkeypatch.setattr(scan_results, 'supabase', fake)
    monkeypatch.setattr(scan_results, '_columns', {'ready': False, 'checked_at': None})
    return fake


def store(database, changes):
    database.table('scans').update(changes).eq('id', 'scan-1').execute()
    return scan_results.load_scan('scan-1')


def test_a_result_comes_back_as_it_was_stored(database):
    scan = store(database, scan_results.result_changes(RESULT, {'enable_ml': True}))
    shown = scan_results.detail(scan)

    assert {key: shown[key] for key in ('score', 'verdict', 'complete', 'kind')} == {
        'score': 46, 'verdict': 'suspicious', 'complete': False, 'kind': 'program'}
    assert shown['checks'] == RESULT['checks']
    assert 'result' not in shown['options']
    listed = database.table('scans').select(scan_results.list_columns()).execute().data[0]
    assert scan_results.summary(listed)['verdict'] == 'suspicious'


def test_the_steps_of_the_score_are_shown_when_they_fit(database):
    found = [{'id': '1', 'finding_type': 'yara', 'severity': 'medium', 'title': 'Rule matched', 'details': {}}]
    scan = store(database, scan_results.result_changes({**RESULT, 'score': 42}, {}))
    shown = scan_results.detail(scan, findings=found)
    assert [part['points'] for part in shown['score_parts']] == [30, 12]
    assert shown['findings'][0]['check'] == 'rules'
    # An older scan was rated in another way, so nothing is explained that is not true.
    older = store(database, scan_results.result_changes({**RESULT, 'score': 46}, {}))
    assert 'score_parts' not in scan_results.detail(older, findings=found)


def test_a_review_is_kept_until_the_scan_runs_again(database):
    scan = store(database, scan_results.result_changes(RESULT, {}))
    scan = store(database, scan_results.review_changes(scan, True, 'Known tool'))
    shown = scan_results.detail(scan)
    assert shown['reviewed_at'] and shown['review_note'] == 'Known tool'
    assert shown['verdict'] == 'suspicious'

    taken_back = scan_results.detail({**scan, **scan_results.review_changes(scan, False, 'x')})
    assert (taken_back['reviewed_at'], taken_back['review_note']) == (None, None)

    again = scan_results.detail(store(database, scan_results.result_changes(RESULT, scan.get('options') or {})))
    assert (again['reviewed_at'], again['review_note']) == (None, None)


def test_older_scans_have_no_verdict(database):
    shown = scan_results.detail({'id': 'old', 'status': 'completed', 'threats_found': 0, 'options': {}})
    assert (shown['verdict'], shown['score'], shown['complete'], shown['checks']) == (None, None, None, [])


def test_a_scan_that_runs_again_does_not_show_its_old_result(database):
    scan = store(database, scan_results.result_changes(RESULT, {}))
    shown = scan_results.detail({**scan, 'status': 'running'})
    assert (shown['verdict'], shown['score'], shown['checks']) == (None, None, [])


def test_private_details_stay_private(database):
    scan = {**store(database, scan_results.result_changes(RESULT, {})), 'user_id': 'user-1',
            'reviewed_at': '2026-12-01', 'review_note': 'Ask Ben'}
    files = [{'id': 'file-1', 'filename': 'a.exe', 'storage_path': '/tmp/uploads/a.exe'}]
    shared = scan_results.detail(scan, files, [], shared=True)
    for text in ('storage_path', '/tmp', 'Ask Ben', 'user-1', 'review', 'retry'):
        assert text not in str({key: value for key, value in shared.items() if key != 'checks'})


def test_retry_needs_a_reason_and_the_file(database, tmp_path):
    kept = tmp_path / 'a.exe'
    kept.write_bytes(b'MZ')
    files, gone = [{'storage_path': str(kept)}], [{'storage_path': str(tmp_path / 'gone.exe')}]
    failed_check = {'id': '1', 'status': 'completed', 'analysis': RESULT}
    hopeless = {**failed_check, 'analysis': {'checks': [{'state': 'failed', 'can_retry': False}]}}

    assert scan_results.can_retry(failed_check, files)
    assert scan_results.can_retry({'id': '1', 'status': 'failed'}, files)
    assert not scan_results.can_retry(failed_check, gone)
    assert not scan_results.can_retry(hopeless, files)
    assert not scan_results.can_retry({**failed_check, 'status': 'running'}, files)


def test_columns_are_looked_up_again_after_a_while(monkeypatch):
    fake = FakeSupabase(result_columns=False)
    monkeypatch.setattr(scan_results, 'supabase', fake)
    monkeypatch.setattr(scan_results, '_columns', {'ready': False, 'checked_at': None})
    assert scan_results.has_result_columns() is False
    fake.result_columns = True
    assert scan_results.has_result_columns() is False
    monkeypatch.setattr(scan_results, 'LOOK_AGAIN_SECONDS', 0)
    assert scan_results.has_result_columns() is True


def test_a_database_problem_is_not_mistaken_for_a_missing_column(monkeypatch):
    class Down:
        def table(self, name):
            raise ConnectionError('no connection')
    monkeypatch.setattr(scan_results, 'supabase', Down())
    monkeypatch.setattr(scan_results, '_columns', {'ready': False, 'checked_at': None})
    with pytest.raises(ConnectionError):
        scan_results.has_result_columns()


def test_an_impossible_id_is_simply_not_found(monkeypatch):
    def refuse(self):
        raise APIError({'code': '22P02', 'message': 'invalid input syntax for type uuid'})
    monkeypatch.setattr(Query, 'execute', refuse)
    monkeypatch.setattr(scan_results, 'supabase', FakeSupabase())
    assert scan_results.load_scan('not-an-id') is None
