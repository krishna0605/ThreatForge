"""Scan, report, share and profile endpoints against rows kept in memory."""
import io
import uuid

import pytest

from app.api import auth, scans, shared
from app.services import report_research_evidence, scan_results, scan_search
from tests.conftest import TEST_USER_ID
from tests.fake_supabase import FakeSupabase

FAILED = {'id': 'malware', 'state': 'failed', 'reason': 'Not reachable.', 'can_retry': True}
CLEAR = {'id': 'file', 'state': 'clear', 'reason': 'Read.', 'can_retry': False}
LINK_ID = str(uuid.UUID(int=9))


def scan_row(scan_id, status='completed', user_id=TEST_USER_ID, **values):
    return {
        'id': scan_id, 'user_id': user_id, 'status': status, 'scan_type': 'full', 'total_files': 1,
        'threats_found': 0, 'duration_seconds': 1.5, 'options': {'enable_ml': True},
        'created_at': '2026-12-01T10:00:00+00:00', 'completed_at': '2026-12-01T10:00:02+00:00', **values,
    }


def rated(score, verdict, *checks):
    return {'score': score, 'verdict': verdict, 'analysis': {
        'score': score, 'verdict': verdict, 'complete': FAILED not in checks, 'kind': 'program', 'checks': list(checks)}}


@pytest.fixture
def database(monkeypatch, tmp_path):
    kept = tmp_path / 'kept.exe'
    kept.write_bytes(b'MZ')
    ids = ('clean', 'incomplete', 'bad', 'old', 'crashed', 'running', 'other')
    fake = FakeSupabase(
        scans=[
            scan_row('clean', **rated(0, 'clean', CLEAR)),
            scan_row('incomplete', **rated(0, 'incomplete', CLEAR, FAILED)),
            scan_row('bad', threats_found=2, **rated(85, 'malicious', CLEAR)),
            scan_row('old', threats_found=1),
            scan_row('crashed', status='failed'),
            scan_row('running', status='running'),
            scan_row('other', user_id='someone-else', **rated(0, 'clean', CLEAR)),
        ],
        scan_files=[{'id': f'file-{name}', 'scan_id': name, 'filename': f'{name}.exe', 'file_size': 10,
                     'storage_path': str(kept)} for name in ids],
        findings=[
            {'id': 'f1', 'scan_id': 'bad', 'severity': 'low', 'finding_type': 'strings', 'title': 'Text'},
            {'id': 'f2', 'scan_id': 'bad', 'severity': 'critical', 'finding_type': 'yara', 'title': 'Rule',
             'confidence': None},
            {'id': 'f3', 'scan_id': 'old', 'severity': 'medium', 'finding_type': 'entropy', 'title': 'Packed'},
        ],
        profiles=[{'id': TEST_USER_ID, 'email': 'user@example.com', 'display_name': 'Old name', 'role': 'analyst'}],
    )
    for module in (scan_results, scan_search, report_research_evidence, scans, shared, auth):
        monkeypatch.setattr(module, 'supabase', fake)
    monkeypatch.setattr(scan_results, '_columns', {'ready': True, 'checked_at': None})
    fake.kept, fake.jobs = kept, []
    monkeypatch.setattr(scans, 'enqueue_scan_job', lambda job, app: fake.jobs.append(job))
    return fake


@pytest.fixture
def call(client, auth_headers, database):
    def send(method, path, **options):
        response = client.open(f'/api{path}', method=method, headers=auth_headers, **options)
        return response.status_code, response.get_json()
    return send


def test_every_place_shows_the_same_result(call, client, database):
    for scan_id, score, verdict in (
        ('clean', 0, 'clean'), ('incomplete', 0, 'incomplete'), ('bad', 85, 'malicious'), ('old', None, None),
    ):
        listed = {scan['id']: scan for scan in call('GET', '/scans?per_page=50')[1]['scans']}[scan_id]
        reported = {scan['id']: scan for scan in call('GET', '/reports')[1]['reports']}[scan_id]
        token = call('POST', f'/scans/{scan_id}/share')[1]['token']
        answers = [
            listed, reported,
            call('GET', f'/scans/{scan_id}')[1], call('GET', f'/scans/{scan_id}?mode=summary')[1],
            call('GET', f'/reports/{scan_id}')[1], call('GET', f'/scans/{scan_id}/report')[1]['report']['summary'],
            client.get(f'/api/shared/{token}').get_json(),
        ]
        assert [(answer['score'], answer['verdict']) for answer in answers] == [(score, verdict)] * 7


def test_an_account_is_needed(client, database):
    for method, path in (
        ('GET', '/scans/bad'), ('POST', '/scans/bad/retry'), ('PUT', '/scans/bad/review'),
        ('GET', '/scans/bad/share'), ('POST', '/scans/bad/share'), ('DELETE', f'/scans/bad/share/{LINK_ID}'),
        ('GET', '/reports'), ('PUT', '/auth/me'),
    ):
        assert client.open(f'/api{path}', method=method).status_code == 401, path
    assert client.get('/api/shared/unknown').status_code == 404


def test_other_peoples_scans_do_not_exist(call):
    for method, path in (
        ('GET', '/scans/other'), ('GET', '/scans/other/report'), ('GET', '/reports/other'),
        ('POST', '/scans/other/retry'), ('POST', '/scans/other/share'), ('GET', '/scans/other/share'),
        ('DELETE', f'/scans/other/share/{LINK_ID}'),
    ):
        assert call(method, path)[0] == 404, path
    assert call('PUT', '/scans/other/review', json={'reviewed': True})[0] == 404
    assert 'other' not in str(call('GET', '/scans?per_page=50')[1])


def test_details(call):
    _, scan = call('GET', '/scans/bad')
    assert [finding['severity'] for finding in scan['findings']] == ['critical', 'low']
    assert scan['research_evidence']['risk_score'] == 0.85
    assert 'storage_path' not in str(scan)
    _, incomplete = call('GET', '/scans/incomplete')
    assert (incomplete['complete'], incomplete['can_retry']) == (False, True)
    assert incomplete['checks'][1]['reason'] == 'Not reachable.'


def test_new_scans_check_captures_unless_told_otherwise(call, app, database, tmp_path, monkeypatch):
    monkeypatch.setitem(app.config, 'UPLOAD_FOLDER', str(tmp_path / 'uploads'))
    for sent, expected in (({}, True), ({'enable_pcap': 'false'}, False)):
        data = {'file': (io.BytesIO(b'x'), 'traffic.pcap'), **sent}
        status, _ = call('POST', '/scans', data=data, content_type='multipart/form-data')
        assert status == 202
        assert database.jobs[-1]['options']['enable_pcap'] is expected
        assert database.rows('scans')[-1]['options'] == database.jobs[-1]['options']


def test_retry(call, database):
    assert call('POST', '/scans/incomplete/retry') == (202, {'scan_id': 'incomplete', 'status': 'queued'})
    [job] = database.jobs
    assert (job['retry'], job['filename'], job['options']) == (True, 'incomplete.exe', {'enable_ml': True})
    row = next(row for row in database.rows('scans') if row['id'] == 'incomplete')
    assert (row['status'], row['completed_at']) == ('queued', None) and row['options']['restarted_at']

    assert call('POST', '/scans/incomplete/retry')[0] == 409
    assert call('POST', '/scans/crashed/retry')[0] == 202
    assert len(database.jobs) == 2


@pytest.mark.parametrize("scan_id,status", [('clean', 409), ('running', 409), ('old', 409), ('missing', 404)])
def test_nothing_to_retry(call, database, scan_id, status):
    assert call('POST', f'/scans/{scan_id}/retry')[0] == status
    assert database.jobs == []


def test_retry_without_the_file(call, database):
    database.kept.unlink()
    status, answer = call('POST', '/scans/incomplete/retry')
    assert status == 410 and 'Upload it again' in answer['error']
    assert call('GET', '/scans/incomplete')[1]['can_retry'] is False


def test_review(call):
    status, saved = call('PUT', '/scans/bad/review', json={'reviewed': True, 'note': '  Test file  '})
    assert status == 200 and saved['reviewed_at'] and saved['review_note'] == 'Test file'
    assert call('GET', '/scans/bad')[1]['review_note'] == 'Test file'
    assert call('PUT', '/scans/bad/review', json={'reviewed': False})[1]['reviewed_at'] is None
    assert call('PUT', '/scans/running/review', json={'reviewed': True})[0] == 409
    assert call('PUT', '/scans/bad/review', json={'note': 'x' * 1001})[0] == 400


def test_share_links(call, client, database):
    assert call('POST', '/scans/running/share')[0] == 409
    status, link = call('POST', '/scans/bad/share')
    assert status == 201
    assert call('POST', '/scans/bad/share')[1]['reused'] is True
    assert [item['id'] for item in call('GET', '/scans/bad/share')[1]['links']] == [link['id']]

    call('PUT', '/scans/bad/review', json={'note': 'Private note'})
    shared_page = client.get(f"/api/shared/{link['token']}")
    assert shared_page.status_code == 200
    for private in ('Private note', 'storage_path', TEST_USER_ID, 'can_retry": true'):
        assert private not in shared_page.get_data(as_text=True)

    assert call('DELETE', f"/scans/clean/share/{link['id']}")[0] == 404
    assert call('DELETE', f"/scans/bad/share/{link['id']}")[0] == 200
    assert call('DELETE', f"/scans/bad/share/{link['id']}")[0] == 404
    assert client.get(f"/api/shared/{link['token']}").status_code == 404
    assert call('GET', '/scans/bad/share')[1]['links'] == []


def test_an_expired_link_is_replaced_not_reused(call, client, database):
    database.rows('shared_reports').append({
        'id': LINK_ID, 'scan_id': 'bad', 'share_token': 'expired', 'is_active': True,
        'created_at': '2026-01-01T00:00:00+00:00', 'expires_at': '2026-01-08T00:00:00+00:00'})
    assert call('POST', '/scans/bad/share')[0] == 201
    assert client.get('/api/shared/expired').status_code == 410
    assert client.get('/api/shared/expired').status_code == 404


@pytest.mark.parametrize("settings,origin,address", [
    ({'FRONTEND_URL': 'https://app.test/'}, 'https://evil.test', 'https://app.test'),
    ({'CORS_ORIGINS': [' https://first.test ', 'https://second.test']}, None, 'https://first.test'),
    ({'CORS_ORIGINS': ['*']}, 'https://sent.test', 'https://sent.test'),
    ({'CORS_ORIGINS': ['*']}, None, 'http://localhost:3000'),
])
def test_address_of_share_links(app, monkeypatch, settings, origin, address):
    for key, value in settings.items():
        monkeypatch.setitem(app.config, key, value)
    with app.test_request_context(headers={'Origin': origin} if origin else {}):
        assert shared.frontend_url() == address


@pytest.mark.parametrize("threat,expected", [
    ('all', {'clean', 'incomplete', 'bad', 'old'}), ('running', {'clean', 'incomplete', 'bad', 'old'}),
    ('clean', {'clean'}), ('incomplete', {'incomplete'}), ('malicious', {'bad'}),
])
def test_report_filter(call, threat, expected):
    _, answer = call('GET', f'/reports?show={threat}')
    assert {report['id'] for report in answer['reports']} == expected
    assert 'confidence' not in str(answer)


def test_change_the_display_name(call):
    status, answer = call('PUT', '/auth/me', json={'display_name': '  New   name ', 'role': 'admin'})
    assert status == 200
    profile = answer.get('data', answer)
    assert (profile['display_name'], profile['role']) == ('New name', 'analyst')
    for bad in ({}, {'display_name': 'x'}, {'display_name': '   '}, {'display_name': 'x' * 51}):
        assert call('PUT', '/auth/me', json=bad)[0] == 400
