"""A scan job, from the queue to the stored result."""
import uuid

import pytest

from app.services import scan_progress, scan_results, scan_runner, scanner
from app.services.scan_checks import CheckFailed
from tests.fake_supabase import FakeSupabase

SCAN_ID, FILE_ID, USER_ID = (str(uuid.UUID(int=number)) for number in (1, 2, 3))
RULE = {
    'id': str(uuid.UUID(int=4)), 'name': 'Marker', 'severity': 'high', 'category': 'custom', 'is_enabled': True,
    'rule_content': 'rule Marker { strings: $a = "marker" condition: $a }',
}


@pytest.fixture(params=[True, False], ids=['new columns', 'older database'])
def setup(request, app, tmp_path, monkeypatch):
    database = FakeSupabase(
        result_columns=request.param,
        scans=[{'id': SCAN_ID, 'user_id': USER_ID, 'status': 'queued', 'options': {'enable_ml': True}}],
        scan_files=[{'id': FILE_ID, 'scan_id': SCAN_ID}],
        yara_rules=[RULE, {**RULE, 'id': 'off', 'is_enabled': False}],
    )
    told = []
    monkeypatch.setattr(scan_results, '_columns', {'ready': False, 'checked_at': None})
    for module in (scan_results, scan_runner):
        monkeypatch.setattr(module, 'supabase', database)
    monkeypatch.setattr(scan_runner, 'notify_scan_finished', lambda *args: told.append((*args[2:4], len(args[4]))))

    def run(contents=b'plain text', **extra):
        path = tmp_path / 'upload'
        path.write_bytes(contents)
        with app.app_context():
            scan_runner.perform_scan_job({
                'scan_id': SCAN_ID, 'scan_file_id': FILE_ID, 'user_id': USER_ID, 'file_path': str(path),
                'filename': 'note.txt', 'options': {'enable_ml': True}, **extra,
            })
        return scan_results.detail(
            scan_results.load_scan(SCAN_ID), [{'storage_path': str(path)}], scan_results.load_findings(SCAN_ID))

    run.database, run.told, run.upload = database, told, tmp_path / 'upload'
    return run


def test_a_clean_file(setup):
    scan = setup()
    assert (scan['status'], scan['verdict'], scan['score'], scan['threats_found']) == ('completed', 'clean', 0, 0)
    assert len(scan['checks']) == 10 and scan['findings'] == []
    assert setup.told == [('note.txt', 'clean', 0)]
    assert not setup.upload.exists()


def test_a_matching_rule(setup):
    scan = setup(b'a marker in the text')
    assert (scan['verdict'], scan['threats_found']) == ('suspicious', 1)
    assert setup.told == [('note.txt', 'high', 1)]
    [match] = setup.database.rows('rule_matches')
    assert (match['rule_name'], match['rule_id']) == ('Marker', RULE['id'])


def test_a_failed_check_can_be_tried_again(setup, monkeypatch):
    class Asleep:
        def __init__(self, base_url):
            pass

        def analyze_image(self, *_):
            raise CheckFailed('The analysis service could not be reached.')

    class Awake(Asleep):
        def analyze_image(self, *_):
            return {'has_hidden_data': False, 'score': 2, 'attached': None, 'bits': {'checked': True, 'score': 2}}

    picture = b'\x89PNG\r\n\x1a\n marker'
    monkeypatch.setattr(scanner, 'MLClient', Asleep)
    monkeypatch.setitem(RULE, 'severity', 'low')
    first = setup(picture, filename='photo.png')
    assert (first['verdict'], first['complete'], first['can_retry']) == ('incomplete', False, True)
    assert setup.told[-1] == ('photo.png', 'incomplete', 1)

    monkeypatch.setattr(scanner, 'MLClient', Awake)
    second = setup(picture, filename='photo.png', retry=True)
    assert (second['verdict'], second['complete'], second['can_retry']) == ('clean', True, False)
    assert len(second['findings']) == 1  # replaced, not added


def test_rules_that_cannot_be_loaded(setup, monkeypatch):
    working = setup.database.table

    def table(name):
        if name == 'yara_rules':
            raise ConnectionError('database password in this message')
        return working(name)
    monkeypatch.setattr(setup.database, 'table', table)
    scan = setup()
    assert scan['verdict'] == 'incomplete'
    assert 'password' not in str(scan)


def test_the_page_sees_each_finished_check(setup, monkeypatch):
    shown = []
    storing = scan_progress.store

    def store(scan_id, states):
        storing(scan_id, states)
        page = scan_results.detail({**scan_results.load_scan(SCAN_ID), 'status': 'running'})
        shown.append([check['id'] for check in page['progress'] if check['state']])
    monkeypatch.setattr(scan_progress, 'store', store)
    assert 'progress' not in setup()
    assert [len(done) for done in shown] == list(range(1, 11))
    assert all(check['state'] is None for check in scan_progress.load(SCAN_ID))


def test_a_scan_ends_even_if_its_progress_cannot_be_stored(setup, monkeypatch):
    def broken(*args):
        raise ConnectionError('gone')
    monkeypatch.setattr(scan_progress, 'store', broken)
    assert setup()['verdict'] == 'clean'


def test_giving_up(setup, tmp_path):
    assert not scan_runner.is_finished(SCAN_ID)
    (tmp_path / 'upload').write_bytes(b'x')
    scan_runner.give_up({'scan_id': SCAN_ID, 'file_path': str(tmp_path / 'upload')})
    assert scan_runner.is_finished(SCAN_ID) and scan_runner.is_finished(str(uuid.UUID(int=99)))
    assert not (tmp_path / 'upload').exists()


def test_a_crash_marks_the_scan_as_failed(setup, monkeypatch):
    def crash(*args, **kwargs):
        raise MemoryError('out of memory')
    monkeypatch.setattr(scan_runner.ScanOrchestrator, 'run_scan', crash)
    scan = setup()
    assert (scan['status'], scan['verdict'], scan['can_retry']) == ('failed', None, True)
    assert setup.told == []


def test_a_notification_problem_does_not_undo_the_scan(setup, monkeypatch):
    def broken(*args):
        raise ConnectionError('mail service down')
    monkeypatch.setattr(scan_runner, 'notify_scan_finished', broken)
    assert setup()['verdict'] == 'clean'


@pytest.mark.parametrize("ruleset,matches", [('all', 1), ('mine', 1), ('builtin', 0), ('custom', 1), ('network', 0)])
def test_choosing_which_rules_to_use(setup, ruleset, matches):
    setup.database.rows('yara_rules')[0]['is_builtin'] = False
    setup(b'a marker in the text', options={'enable_ml': True, 'yara_ruleset': ruleset})
    assert len(setup.database.rows('rule_matches')) == matches
