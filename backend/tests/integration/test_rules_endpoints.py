"""Rule endpoints against rows kept in memory, with the real rule checker."""
import io
import uuid

import pytest

from app.api import rules
from app.services import activity
from tests.conftest import TEST_USER_ID
from tests.fake_supabase import FakeSupabase

OWN, BUILT_IN, OTHER = (str(uuid.UUID(int=number)) for number in (1, 2, 3))
CONTENT = (
    'rule finds_word {\n  meta:\n    description = "Finds a word"\n'
    '  strings:\n    $a = "needle"\n  condition:\n    $a\n}')
BROKEN = CONTENT.replace('    $a\n}', '    $b\n}')


def rule(rule_id, **values):
    return {'id': rule_id, 'user_id': TEST_USER_ID, 'name': 'Word', 'category': 'custom', 'severity': 'low',
            'rule_content': CONTENT, 'is_enabled': True, 'is_builtin': False,
            'created_at': f'2026-12-0{rule_id[-1]}T10:00:00+00:00', 'updated_at': None, **values}


@pytest.fixture
def database(monkeypatch):
    fake = FakeSupabase(yara_rules=[
        rule(OWN), rule(BUILT_IN, user_id=None, is_builtin=True), rule(OTHER, user_id='someone else')])
    for module in (activity, rules):
        monkeypatch.setattr(module, 'supabase', fake)
    return fake


@pytest.mark.parametrize('method, path', [
    ('get', '/rules'), ('post', '/rules'), ('get', f'/rules/{OWN}'), ('put', f'/rules/{OWN}'),
    ('delete', f'/rules/{OWN}'), ('post', '/rules/validate'), ('post', '/rules/test'),
])
def test_rules_need_a_signed_in_person(client, database, method, path):
    assert getattr(client, method)(f'/api{path}').status_code == 401


def test_the_list_describes_rules_without_their_text(client, database, auth_headers):
    listed = client.get('/api/rules', headers=auth_headers).get_json()['rules']
    assert (listed[0]['description'], listed[0]['rule_count']) == ('Finds a word', 1)
    assert 'rule_content' not in listed[0]
    assert listed[-1]['is_builtin']


def test_only_own_and_built_in_rules_can_be_read(client, database, auth_headers):
    for rule_id, status in ((OWN, 200), (BUILT_IN, 200), (OTHER, 404), (str(uuid.UUID(int=9)), 404)):
        assert client.get(f'/api/rules/{rule_id}', headers=auth_headers).status_code == status


def test_a_new_rule_is_checked_and_saved(client, database, auth_headers):
    answer = client.post('/api/rules', json={'name': '  My   rule ', 'rule_content': CONTENT}, headers=auth_headers)
    assert answer.status_code == 201
    saved = database.rows('yara_rules')[-1]
    assert (saved['name'], saved['user_id'], saved['is_builtin']) == ('My rule', TEST_USER_ID, False)
    assert [row['action'] for row in database.rows('audit_logs')] == ['rule_created']


@pytest.mark.parametrize('wanted, reason', [
    ({'name': 'x', 'rule_content': BROKEN}, 'Line 7: Undefined string "$b"'),
    ({'name': ' ', 'rule_content': CONTENT}, 'Validation error'),
    ({'name': 'x', 'rule_content': CONTENT, 'category': 'a,is_builtin.eq.true'}, 'Validation error'),
    ({'name': 'x'}, 'Validation error'),
])
def test_unusable_rules_are_refused(client, database, auth_headers, wanted, reason):
    answer = client.post('/api/rules', json=wanted, headers=auth_headers)
    assert (answer.status_code, answer.get_json()['error']) == (400, reason)
    assert len(database.rows('yara_rules')) == 3


def test_only_own_rules_can_be_changed(client, database, auth_headers):
    for rule_id, status in ((OWN, 200), (BUILT_IN, 403), (OTHER, 404)):
        answer = client.put(f'/api/rules/{rule_id}', json={'is_enabled': False}, headers=auth_headers)
        assert answer.status_code == status
    assert [row['is_enabled'] for row in database.rows('yara_rules')] == [False, True, True]
    answer = client.put(f'/api/rules/{OWN}', json={'rule_content': BROKEN}, headers=auth_headers)
    assert answer.status_code == 400
    assert database.rows('yara_rules')[0]['rule_content'] == CONTENT


def test_only_own_rules_can_be_deleted(client, database, auth_headers):
    for rule_id, status in ((BUILT_IN, 403), (OTHER, 404), (OWN, 200), (OWN, 404)):
        assert client.delete(f'/api/rules/{rule_id}', headers=auth_headers).status_code == status
    assert len(database.rows('yara_rules')) == 2


@pytest.mark.parametrize('text,ordinary', [
    ('$a = "suspicious" nocase', True), ('$a = "This program cannot be run in DOS mode"', True),
    ('$a = "k7Jq-unlikely-to-be-anywhere-9xZ"', False),
])
def test_a_rule_that_matches_ordinary_files_comes_with_a_warning(client, auth_headers, text, ordinary):
    rule_text = f'rule one {{ strings: {text} condition: $a }}'
    answer = client.post('/api/rules/validate', json={'rule_content': rule_text}, headers=auth_headers).get_json()
    assert answer['valid'] and ['ordinary files' in remark['message'] for remark in answer['warnings']] == [True] * ordinary


def test_checking_names_the_line(client, auth_headers):
    answer = client.post('/api/rules/validate', json={'rule_content': BROKEN}, headers=auth_headers).get_json()
    assert (answer['valid'], answer['errors'][0]['line']) == (False, 7)


class TestTrying:
    def ask(self, client, auth_headers, **form):
        return client.post('/api/rules/test', data=form, headers=auth_headers)

    def test_on_a_file_and_on_text(self, client, auth_headers):
        file = (io.BytesIO(b'a needle'), 'sample.txt')
        for sample in ({'file': file}, {'text': 'a needle'}):
            matches = self.ask(client, auth_headers, rule_content=CONTENT, **sample).get_json()['matches']
            assert [(match['rule_name'], match['places'][0]['offset']) for match in matches] == [('finds_word', 2)]
        assert self.ask(client, auth_headers, rule_content=CONTENT, text='hay').get_json()['matches'] == []

    def test_it_needs_a_working_rule_and_something_to_read(self, client, auth_headers):
        assert self.ask(client, auth_headers, rule_content=CONTENT).status_code == 400
        assert self.ask(client, auth_headers, text='a needle').status_code == 400
        assert 'Line 7' in self.ask(client, auth_headers, rule_content=BROKEN, text='x').get_json()['error']
