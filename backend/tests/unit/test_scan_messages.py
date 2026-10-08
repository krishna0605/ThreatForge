"""Notifications and emails say what really happened to a scan."""
import pytest

from app.services import notifications, scan_results
from app.services.email_templates import level_color, scan_complete_email, threat_alert_email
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


def test_an_incomplete_scan_is_never_called_clean():
    mail = scan_complete_email('scan-id-1', 'photo.png', 0, 'incomplete', 3)
    assert 'INCOMPLETE' in mail['subject']
    assert 'CLEAN' not in mail['subject'] + mail['html']


def test_alert_shows_the_findings_as_text():
    finding = {'finding_type': 'yara', 'severity': 'high', 'title': 'Rule matched: <b>x</b>'}
    html = threat_alert_email('scan-id-1', 'a.exe', 'high', 1, [finding])['html']
    assert 'yara' in html and '&lt;b&gt;x&lt;/b&gt;' in html
    assert 'noqa' not in html


@pytest.fixture
def messages(monkeypatch):
    database = FakeSupabase(
        profiles=[{'id': 'user-1', 'email': 'user@example.test'}],
        notification_preferences=[{
            'user_id': 'user-1', 'email_scan_completions': True, 'email_weekly_digest': True}],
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
    monkeypatch.setattr(scan_results, '_columns', {'ready': True, 'checked_at': None})
    monkeypatch.setattr(notifications, '_send_email', lambda to, subject, html: sent.append((to, subject, html)))
    return database, sent


def test_incomplete_scan_notification(messages):
    database, sent = messages
    notifications.notify_scan_complete('user-1', 'scan-2', '2.exe', 0, 'incomplete', 2)
    assert 'could not run' in database.rows('notifications')[0]['message']
    assert 'INCOMPLETE' in sent[0][1]


def test_weekly_digest_counts_the_stored_results(messages):
    database, sent = messages
    notifications.send_weekly_digest('user-1')
    assert database.rows('notifications')[0]['metadata'] == {'total_scans': 3, 'total_threats': 1}
    html = sent[0][2]
    assert all(word in html for word in ('CRITICAL', 'INCOMPLETE', 'NOT RATED'))


def test_no_digest_without_the_data(messages, monkeypatch):
    def down():
        raise ConnectionError('no connection')
    monkeypatch.setattr(notifications, 'list_columns', down)
    notifications.send_weekly_digest('user-1')
    assert messages[1] == []


def test_messages_say_what_was_found_in_plain_words(messages):
    database, _ = messages
    for level, findings in (('clean', 0), ('clean', 2), ('suspicious', 1), ('high', 3)):
        notifications.notify_scan_complete('user-1', 'scan-1', '1.exe', findings, level, 1)
    notifications.notify_threat_detected('user-1', 'scan-1', '1.exe', 'critical', 3, [])
    stored = database.rows('notifications')
    assert [row['message'] for row in stored[:4]] == [
        'Clean. No check found anything unusual.',
        'Clean. 2 findings noted, none of them serious.',
        'Suspicious. 1 finding to look at.',
        'High risk. 3 findings to look at.',
    ]
    assert stored[4]['title'] == 'Critical risk: 1.exe'
