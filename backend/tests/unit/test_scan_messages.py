"""Notifications and emails say what really happened to a scan."""
import pytest

from app.services import notifications, scan_results
from app.services.email_templates import level_color, scan_email
from app.services.verdict import threat_level
from tests.fake_supabase import FakeSupabase


@pytest.mark.parametrize("result,level", [
    ({'score': 85, 'verdict': 'malicious'}, 'critical'),
    ({'score': 40, 'verdict': 'suspicious'}, 'medium'),
    ({'score': 12, 'verdict': 'clean'}, 'clean'),
    ({'score': 0, 'verdict': 'incomplete'}, 'incomplete'),
    ({'score': None, 'verdict': None}, 'not rated'),
])
def test_level_named_in_messages(result, level):
    assert threat_level(result) == level


def test_only_a_clean_scan_is_green():
    green = level_color('clean')
    assert green not in {level_color(level) for level in ('incomplete', 'not rated', 'medium', 'critical')}


def test_an_email_shows_the_findings_as_text():
    finding = {'severity': 'high', 'title': 'Rule matched: <b>x</b>'}
    mail = scan_email('High risk: a.exe', 'Look at it.', [finding], 'https://app.example.com/scans/1', '')
    assert '&lt;b&gt;x&lt;/b&gt;' in mail['html'] and '<b>x' not in mail['html']
    assert 'href="https://app.example.com/scans/1"' in mail['html']


@pytest.fixture
def messages(app, monkeypatch):
    database = FakeSupabase(
        profiles=[{'id': 'user-1', 'email': 'user@example.com'}],
        notification_preferences=[{'user_id': 'user-1', 'email_weekly_digest': True}],
        scan_files=[{'id': f'file-{n}', 'scan_id': f'scan-{n}', 'filename': f'{n}.exe'} for n in (1, 2, 3)],
        scans=[
            {'id': f'scan-{n}', 'user_id': 'user-1', 'status': status, 'score': score, 'verdict': verdict,
             'created_at': f'2999-12-0{n}'}
            for n, status, score, verdict in (
                (1, 'completed', 90, 'malicious'), (2, 'completed', 0, 'incomplete'), (3, 'failed', None, None))
        ],
    )
    sent = []
    for module in (notifications, scan_results):
        monkeypatch.setattr(module, 'supabase', database)
    monkeypatch.setenv('RESEND_API_KEY', 'test-key')
    monkeypatch.setattr(scan_results, '_columns', {'ready': True, 'checked_at': None})
    monkeypatch.setattr(notifications, '_send_email', lambda to, subject, html: sent.append((to, subject, html)) or True)
    with app.app_context():
        yield database, sent


def finish(level, count, name='1.exe'):
    findings = [{'severity': 'high', 'title': f'Finding {n}'} for n in range(count)]
    notifications.notify_scan_finished('user-1', 'scan-1', name, level, findings)


def test_messages_say_what_was_found_in_plain_words(messages):
    database, sent = messages
    for level, count in (('clean', 0), ('clean', 2), ('medium', 1), ('high', 3), ('incomplete', 0)):
        finish(level, count)
    stored = database.rows('notifications')
    assert [row['message'] for row in stored] == [
        'Clean. No check found anything unusual.',
        'Clean. 2 findings noted, none of them serious.',
        'Medium risk. 1 finding to look at.',
        'Do not open this file. 3 findings to look at.',
        'Some checks could not run, so the result is incomplete. Open the scan to see which ones.',
    ]
    assert [row['title'] for row in stored][2:4] == ['Scan complete: 1.exe', 'High risk: 1.exe']
    assert all('Clean' not in mail[2] for mail in sent[2:])


def test_a_dangerous_file_is_reported_once_on_each_channel(messages, monkeypatch):
    database, sent = messages
    pushed = []
    monkeypatch.setattr(notifications, '_send_push', lambda _, title, *rest: pushed.append(title) or True)
    finish('critical', 7)
    assert len(database.rows('notifications')) == len(sent) == len(pushed) == 1
    assert 'Finding 4' in sent[0][2] and 'Finding 5' not in sent[0][2]


def test_choices_are_respected(messages, monkeypatch):
    database, sent = messages
    database.rows('notification_preferences')[0].update(email_scan_completions=False, email_threat_alerts=True)
    finish('clean', 0)
    assert sent == []
    finish('high', 1)
    assert len(sent) == 1
    database.rows('notification_preferences')[0]['email_threat_alerts'] = False
    finish('high', 1)
    assert len(sent) == 1 and len(database.rows('notifications')) == 3


def test_a_browser_that_left_is_forgotten(messages, monkeypatch):
    database, _ = messages
    database.rows('notification_preferences')[0]['push_subscription'] = {'endpoint': 'x'}
    monkeypatch.setattr(notifications, '_send_push', lambda *_: None)
    finish('high', 1)
    assert database.rows('notification_preferences')[0]['push_subscription'] is None


def test_weekly_digest_counts_the_stored_results(messages):
    _, sent = messages
    assert notifications.send_weekly_digest('user-1')
    assert '3 files were scanned in the last seven days, and 1 of them needs attention.' in sent[0][2]
    assert all(word in sent[0][2] for word in ('Critical risk', 'Incomplete', 'Not rated'))


def test_no_digest_without_the_data(messages, monkeypatch):
    def down():
        raise ConnectionError('no connection')
    monkeypatch.setattr(notifications, 'list_columns', down)
    assert not notifications.send_weekly_digest('user-1')
    assert messages[1] == []
