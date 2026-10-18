"""Messages about finished scans: in the app, by email and in the browser."""
import json
import logging
import os
from datetime import datetime, timedelta, timezone

from ..supabase_client import supabase
from ..utils.links import frontend_url
from .email_templates import level_text, page, scan_email, weekly_email
from .scan_results import list_columns, summary
from .verdict import threat_level

logger = logging.getLogger('threatforge.notifications')

DEFAULTS = {
    'email_threat_alerts': True,
    'email_scan_completions': True,
    'email_weekly_digest': False,
    'push_critical_alerts': True,
    'push_scan_updates': False,
}
ALARMING = ('critical', 'high')
SETTINGS_PAGE = '/settings/notifications'
SHOWN_IN_DIGEST = 10
GONE = (404, 410)


def email_ready() -> bool:
    return bool(os.environ.get('RESEND_API_KEY'))


def push_key() -> str | None:
    """The key a browser needs to accept messages from this server, or None when push is not set up."""
    public, private = os.environ.get('VAPID_PUBLIC_KEY'), _vapid_private()
    return public if public and private else None


def _vapid_private() -> str:
    return os.environ.get('VAPID_PRIVATE_KEY', '')


def _vapid_email() -> str:
    return os.environ.get('VAPID_CLAIMS_EMAIL', 'admin@threatforge.dev')


def _from_email() -> str:
    return os.environ.get('RESEND_FROM_EMAIL', 'ThreatForge <noreply@threatforge.dev>')


def preferences(user_id: str) -> dict:
    """What a person chose, with the defaults for the rest."""
    try:
        rows = supabase.table('notification_preferences').select('*').eq('user_id', user_id).limit(1).execute().data
    except Exception:
        logger.exception('Could not load the notification preferences')
        rows = []
    return {**DEFAULTS, 'push_subscription': None, **(rows[0] if rows else {})}


def _email_address(user_id: str) -> str | None:
    rows = supabase.table('profiles').select('email').eq('id', user_id).limit(1).execute().data
    return rows[0]['email'] if rows else None


def _save(user_id: str, kind: str, title: str, message: str, metadata: dict):
    try:
        supabase.table('notifications').insert({
            'user_id': user_id, 'type': kind, 'channel': 'in_app',
            'title': title, 'message': message, 'metadata': metadata,
        }).execute()
    except Exception:
        logger.exception('Could not save a notification')


def _send_email(to: str, subject: str, html: str) -> bool:
    if not email_ready():
        return False
    try:
        import resend
        resend.api_key = os.environ['RESEND_API_KEY']
        resend.Emails.send({'from': _from_email(), 'to': [to], 'subject': subject, 'html': html})
        return True
    except Exception:
        logger.exception('Could not send an email')
        return False


def _send_push(subscription: dict, title: str, body: str, url: str = '/dashboard') -> bool | None:
    """Whether the message was accepted, or None when the browser no longer wants any."""
    if not _vapid_private() or not subscription:
        return False
    from pywebpush import WebPushException, webpush
    try:
        webpush(
            subscription_info=subscription,
            data=json.dumps({'title': title, 'body': body, 'url': url}),
            vapid_private_key=_vapid_private(),
            vapid_claims={'sub': f'mailto:{_vapid_email()}'},
            timeout=10,
        )
        return True
    except WebPushException as error:
        if error.response is not None and error.response.status_code in GONE:
            return None
        logger.warning('A browser message was refused: %s', error)
    except Exception:
        logger.exception('Could not send a browser message')
    return False


def _push(user_id: str, chosen: dict, title: str, body: str, url: str) -> bool:
    sent = _send_push(chosen['push_subscription'], title, body, url)
    if sent is None:
        supabase.table('notification_preferences').update({'push_subscription': None}) \
            .eq('user_id', user_id).execute()
    return bool(sent)


def _result_text(level: str, findings: int) -> str:
    amount = '1 finding' if findings == 1 else f'{findings} findings'
    if level == 'incomplete':
        return 'Some checks could not run, so the result is incomplete. Open the scan to see which ones.'
    if level in ALARMING:
        return f'Do not open this file. {amount} to look at.'
    if level == 'clean' and not findings:
        return 'Clean. No check found anything unusual.'
    if level == 'clean':
        return f'Clean. {amount} noted, none of them serious.'
    return f'{level_text(level)}. {amount} to look at.'


def notify_scan_finished(user_id: str, scan_id: str, filename: str, level: str, findings: list[dict]):
    """Tell someone that their scan is done, once on every channel they chose."""
    serious = level in ALARMING
    title = f'{level_text(level)}: {filename}' if serious else f'Scan complete: {filename}'
    message = _result_text(level, len(findings))
    _save(user_id, 'threat_alert' if serious else 'scan_complete', title, message,
          {'scan_id': scan_id, 'threat_level': level})

    chosen = preferences(user_id)
    if chosen['email_scan_completions'] or (serious and chosen['email_threat_alerts']):
        address = _email_address(user_id) if email_ready() else None
        if address:
            mail = scan_email(title, message, findings if serious else [],
                              f'{frontend_url()}/scans/{scan_id}', f'{frontend_url()}{SETTINGS_PAGE}')
            _send_email(address, mail['subject'], mail['html'])
    if chosen['push_scan_updates'] or (serious and chosen['push_critical_alerts']):
        _push(user_id, chosen, title, message, f'/scans/{scan_id}')


def send_weekly_digest(user_id: str) -> bool:
    """Email the scans of the last seven days. Nothing is sent after a week without scans."""
    if not preferences(user_id)['email_weekly_digest'] or not email_ready():
        return False
    since = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    try:
        rows = supabase.table('scans').select(f'{list_columns()},scan_files(filename)') \
            .eq('user_id', user_id).gte('created_at', since).order('created_at', desc=True).execute().data or []
        address = _email_address(user_id)
    except Exception:
        # Better no digest than one that says there were no scans
        logger.exception('Could not gather the weekly digest')
        return False
    if not rows or not address:
        return False

    scans = [{
        'filename': (row.get('scan_files') or [{}])[0].get('filename'),
        'threat_level': threat_level(summary(row)),
    } for row in rows]
    count = sum(1 for scan in scans if scan['threat_level'] in (*ALARMING, 'medium'))
    scanned = '1 file was scanned' if len(scans) == 1 else f'{len(scans)} files were scanned'
    text = f"{scanned} in the last seven days, and {count or 'none'} of them need{'s' if count == 1 else ''} attention."
    mail = weekly_email(text, scans[:SHOWN_IN_DIGEST], f'{frontend_url()}/scans', f'{frontend_url()}{SETTINGS_PAGE}')
    return _send_email(address, mail['subject'], mail['html'])


def send_test_notification(user_id: str) -> dict:
    """Send one test message on every channel that is set up, and say which ones worked."""
    title, text = 'Test message', 'Messages from ThreatForge arrive here.'
    _save(user_id, 'test', title, text, {})
    address = _email_address(user_id) if email_ready() else None
    return {
        'email': bool(address) and _send_email(
            address, title, page(title, text, settings=f'{frontend_url()}{SETTINGS_PAGE}')),
        'push': _push(user_id, preferences(user_id), title, text, SETTINGS_PAGE),
    }
