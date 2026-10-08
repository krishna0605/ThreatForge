"""Finding, counting and deleting scans, before and after migration 0004."""
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.services import scan_results, scan_search
from tests.conftest import TEST_USER_ID
from tests.fake_supabase import FakeSupabase

NOW = datetime.now(timezone.utc)
HASH = 'ab12' * 16
SCANS = {
    # name: (status, score, verdict, reviewed, days ago, owner)
    'report_final.pdf': ('completed', 0, 'clean', False, 0, 'me'),
    'Setup.exe': ('completed', 92, 'malicious', False, 1, 'me'),
    'tool.exe': ('completed', 45, 'suspicious', True, 3, 'me'),
    'capture.pcapng': ('completed', 0, 'incomplete', False, 20, 'me'),
    'before.exe': ('completed', None, None, False, 60, 'me'),
    'broken.zip': ('failed', None, None, False, 0, 'me'),
    'waiting.png': ('queued', None, None, False, 0, 'me'),
    'theirs.exe': ('completed', 95, 'malicious', False, 0, 'someone else'),
}
IDS = {name: str(uuid.UUID(int=number)) for number, name in enumerate(SCANS, 1)}


@pytest.fixture(params=[True, False], ids=['new columns', 'older database'])
def database(request, monkeypatch, tmp_path):
    scans, files = [], []
    for name, (status, score, verdict, reviewed, ago, owner) in SCANS.items():
        created = (NOW - timedelta(days=ago, seconds=len(scans))).isoformat()
        row = {'id': IDS[name], 'user_id': TEST_USER_ID if owner == 'me' else owner, 'status': status,
               'created_at': created, 'options': {}}
        if request.param:
            row.update(score=score, verdict=verdict, reviewed_at=created if reviewed else None)
        else:
            row['options'] = {**({'result': {'score': score, 'verdict': verdict}} if verdict else {}),
                              **({'review': {'at': created}} if reviewed else {})}
        scans.append(row)
        path = tmp_path / name
        path.write_text('x')
        files.append({'id': name, 'scan_id': IDS[name], 'filename': name, 'file_size': 5, 'storage_path': str(path),
                      'file_hash_sha256': HASH if name == 'tool.exe' else None})
    fake = FakeSupabase(result_columns=request.param, scans=scans, scan_files=files, findings=[
        {'id': '1', 'scan_id': IDS['Setup.exe'], 'finding_type': 'yara', 'severity': 'critical'},
        {'id': '2', 'scan_id': IDS['Setup.exe'], 'finding_type': 'strings', 'severity': 'info'},
        {'id': '3', 'scan_id': IDS['tool.exe'], 'finding_type': 'yara', 'severity': 'medium'},
        {'id': '4', 'scan_id': IDS['theirs.exe'], 'finding_type': 'yara', 'severity': 'critical'},
    ])
    for module in (scan_results, scan_search):
        monkeypatch.setattr(module, 'supabase', fake)
    monkeypatch.setattr(scan_results, '_columns', {'ready': False, 'checked_at': None})
    fake.folder = tmp_path
    return fake


@pytest.fixture
def ask(client, auth_headers, database):
    def names(query='', place='scans'):
        answer = client.get(f'/api/{place}?{query}', headers=auth_headers)
        assert answer.status_code == 200
        return [scan['filename'] for scan in answer.get_json()[place]]
    return names


@pytest.mark.parametrize("query,expected", [
    ('', ['report_final.pdf', 'broken.zip', 'waiting.png', 'Setup.exe', 'tool.exe', 'capture.pcapng', 'before.exe']),
    ('show=running', ['waiting.png']),
    ('show=failed', ['broken.zip']),
    ('show=malicious', ['Setup.exe']),
    ('show=to_review', ['Setup.exe', 'capture.pcapng']),
    ('show=reviewed', ['tool.exe']),
    ('days=7&show=finished', ['report_final.pdf', 'Setup.exe', 'tool.exe']),
    ('sort=score&show=finished', ['Setup.exe', 'tool.exe', 'report_final.pdf', 'capture.pcapng', 'before.exe']),
    ('sort=oldest&per_page=1', ['before.exe']),
    ('q=SETUP', ['Setup.exe']),
    ('q=report final', ['report_final.pdf']),
    ('q=t_ol', []),
    ('q=%25', []),
    (f'q={HASH[:14].upper()}', ['tool.exe']),
    (f'q={IDS["broken.zip"]}', ['broken.zip']),
    (f'q={IDS["theirs.exe"]}', []),
    ('q=.exe&show=suspicious', ['tool.exe']),
])
def test_finding_scans(ask, query, expected):
    assert ask(query) == expected


def test_reports_are_finished_scans(ask):
    assert ask(place='reports') == ['report_final.pdf', 'Setup.exe', 'tool.exe', 'capture.pcapng', 'before.exe']
    assert ask('show=running', 'reports') == ask(place='reports')


def test_pages(client, auth_headers, database):
    answer = client.get('/api/scans?page=2&per_page=3', headers=auth_headers).get_json()
    assert len(answer['scans']) == 3
    assert answer['pagination'] == {
        'page': 2, 'per_page': 3, 'total': 7, 'pages': 3, 'has_next': True, 'has_prev': True}


def test_dashboard_numbers(client, auth_headers, database, monkeypatch):
    monkeypatch.setattr(scan_search, 'PAGE', 2)  # also proves that every page is read
    answer = client.get('/api/dashboard/overview', headers=auth_headers).get_json()
    assert answer['counts'] == {
        'total': 7, 'running': 1, 'failed': 1, 'to_review': 2,
        'clean': 1, 'suspicious': 1, 'malicious': 1, 'incomplete': 1}
    assert answer['found'] == {'yara': 2}
    assert answer['severity'] == {'critical': 1, 'high': 0, 'medium': 1}
    assert len(answer['activity']) == 7 and answer['activity'][-1]['date'] == NOW.date().isoformat()
    assert sum(day['scans'] for day in answer['activity']) == 5
    assert sum(day['flagged'] for day in answer['activity']) == 2


def test_dashboard_days_begin_at_the_readers_midnight(client, auth_headers, database):
    for offset in (330, -480):
        answer = client.get(f'/api/dashboard/overview?offset={offset}', headers=auth_headers).get_json()
        assert answer['activity'][-1]['date'] == (NOW + timedelta(minutes=offset)).date().isoformat()


def test_a_new_account_has_no_invented_numbers(client, auth_headers, database):
    database.tables = {}
    answer = client.get('/api/dashboard/overview', headers=auth_headers).get_json()
    assert set(answer['counts'].values()) | set(answer['severity'].values()) == {0} and answer['found'] == {}


def test_deleting(client, auth_headers, database, ask):
    wanted = [IDS['Setup.exe'], IDS['theirs.exe'], 'not an id']
    answer = client.post('/api/reports/batch-delete', headers=auth_headers, json={'ids': wanted})
    assert answer.get_json() == {'deleted': 1}
    assert not (database.folder / 'Setup.exe').exists() and (database.folder / 'theirs.exe').exists()
    assert client.delete(f"/api/scans/{IDS['tool.exe']}", headers=auth_headers).status_code == 200
    assert client.delete(f"/api/scans/{IDS['theirs.exe']}", headers=auth_headers).status_code == 404
    assert ask('q=.exe') == ['before.exe']
    assert len(database.rows('scans')) == 6
    for ids in ([], 'all', None, ['x'] * 101):
        assert client.post('/api/reports/batch-delete', headers=auth_headers, json={'ids': ids}).status_code == 400
