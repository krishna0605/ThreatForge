"""Stores the result of a scan and turns stored scans into answers for the app.

Every list, page, report and shared link gets its scan data from here, so they all show the
same score and verdict.
"""
import logging
import os
import time
from datetime import datetime, timezone

from postgrest.exceptions import APIError

from ..supabase_client import supabase
from . import older_scans, scan_progress
from .scan_checks import failed_checks
from .verdict import WORST_FIRST, score_parts

logger = logging.getLogger('threatforge.scan_results')

RESULT_VERSION = 1
UNKNOWN_COLUMN, NOT_AN_ID = '42703', '22P02'  # PostgreSQL error codes
LOOK_AGAIN_SECONDS = 300
BASIC_COLUMNS = (
    'id,user_id,status,scan_type,total_files,threats_found,duration_seconds,created_at,completed_at'
)
# Kept inside `options` for the app's own use, and never sent to the browser.
PRIVATE_OPTIONS = ('result', 'review', 'restarted_at')
FILE_FIELDS = ('id', 'filename', 'file_hash_sha256', 'mime_type', 'file_size', 'entropy', 'uploaded_at')
FINDING_FIELDS = (
    'id', 'finding_type', 'severity', 'title', 'description', 'confidence', 'details',
    'remediation', 'detected_at',
)

_columns = {'ready': False, 'checked_at': None}


def has_result_columns() -> bool:
    """Whether migration 0004 has been applied. Without it, results are kept in `options`."""
    if _columns['ready']:
        return True
    checked_at = _columns['checked_at']
    if checked_at is not None and time.monotonic() - checked_at < LOOK_AGAIN_SECONDS:
        return False
    try:
        supabase.table('scans').select('analysis,score,verdict,review_note').limit(1).execute()
        _columns['ready'] = True
    except APIError as error:
        if error.code != UNKNOWN_COLUMN:
            raise
        _columns['checked_at'] = time.monotonic()
        logger.info('Migration 0004 is not applied yet, so scan results are kept in the options')
    return _columns['ready']


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def result_changes(result: dict, options: dict) -> dict:
    """The column changes that store a finished scan."""
    analysis = {
        'version': RESULT_VERSION,
        **{key: result[key] for key in ('kind', 'kind_label', 'score', 'verdict', 'complete', 'checks')},
    }
    if has_result_columns():
        return {
            'analysis': analysis, 'score': result['score'], 'verdict': result['verdict'],
            'reviewed_at': None, 'review_note': None,
        }
    return {'options': {**public_options(options), 'result': analysis}}


def review_changes(scan: dict, reviewed: bool, note: str | None) -> dict:
    """The column changes that mark a scan as reviewed, or take that back."""
    at = now() if reviewed else None
    note = note if reviewed else None
    if has_result_columns():
        return {'reviewed_at': at, 'review_note': note}
    options = dict(scan.get('options') or {})
    options.pop('review', None)
    if reviewed:
        options['review'] = {'at': at, 'note': note}
    return {'options': options}


def list_columns() -> str:
    """The columns a list needs, without the full result when that can be avoided."""
    return f'{BASIC_COLUMNS},score,verdict,reviewed_at' if has_result_columns() else f'{BASIC_COLUMNS},options'


def public_options(options: dict | None) -> dict:
    return {key: value for key, value in (options or {}).items() if key not in PRIVATE_OPTIONS}


def load_scan(scan_id: str, user_id: str | None = None) -> dict | None:
    """One scan, or None when it does not exist or belongs to someone else."""
    query = supabase.table('scans').select('*').eq('id', scan_id)
    if user_id:
        query = query.eq('user_id', user_id)
    try:
        rows = query.limit(1).execute().data
    except APIError as error:
        if error.code == NOT_AN_ID:
            return None
        raise
    return rows[0] if rows else None


def load_files(scan_id: str) -> list[dict]:
    return supabase.table('scan_files').select('*').eq('scan_id', scan_id).execute().data or []


def load_findings(scan_id: str) -> list[dict]:
    """The findings of a scan, worst first."""
    rows = supabase.table('findings').select('*, rule_matches(rule_name, matched_strings)') \
        .eq('scan_id', scan_id).execute().data or []
    return sorted(rows, key=lambda row: WORST_FIRST.index(row.get('severity') or 'info'))


def stored_result(scan: dict) -> dict:
    return scan.get('analysis') or (scan.get('options') or {}).get('result') or {}


def summary(scan: dict) -> dict:
    """What every list shows. Scans from before results were stored have no verdict."""
    result = stored_result(scan)
    review = (scan.get('options') or {}).get('review') or {}
    finished = scan.get('status') == 'completed'
    score = scan.get('score') if scan.get('score') is not None else result.get('score')
    return {
        'id': scan['id'],
        'status': scan.get('status'),
        'scan_type': scan.get('scan_type'),
        'total_files': scan.get('total_files'),
        'threats_found': scan.get('threats_found') or 0,
        'duration_seconds': scan.get('duration_seconds'),
        'created_at': scan.get('created_at'),
        'completed_at': scan.get('completed_at'),
        'score': score if finished else None,
        'verdict': (scan.get('verdict') or result.get('verdict')) if finished else None,
        'reviewed_at': scan.get('reviewed_at') or review.get('at'),
    }


def detail(scan: dict, files: list[dict] | None = None, findings: list[dict] | None = None,
           shared: bool = False) -> dict:
    """Everything one scan page needs. A shared page gets no private notes."""
    finished = scan.get('status') == 'completed'
    result = stored_result(scan) if finished else {}
    shown = [present_finding(finding) for finding in findings or []]
    checks = result.get('checks') or []
    if finished and not result:
        shown = older_scans.name_text_findings(shown)
        checks = older_scans.checks_of(public_options(scan.get('options')), files or [], shown)
    answer = {
        **summary(scan),
        'options': public_options(scan.get('options')),
        'kind': result.get('kind'),
        'kind_label': result.get('kind_label'),
        'complete': result.get('complete'),
        'checks': checks,
        'files': [{key: file.get(key) for key in FILE_FIELDS} for file in files or []],
        'findings': shown,
    }
    # Scans from before a check changed its mind keep their score, so the steps have to fit it.
    parts = score_parts(shown)
    if answer['score'] is not None and sum(part['points'] for part in parts) == answer['score']:
        answer['score_parts'] = parts
    if scan.get('status') == 'running':
        answer['progress'] = scan_progress.load(scan['id'])
    if shared:
        answer.pop('reviewed_at')
        return answer
    review = (scan.get('options') or {}).get('review') or {}
    answer['review_note'] = scan.get('review_note') or review.get('note')
    answer['can_retry'] = can_retry(scan, files)
    return answer


def present_finding(finding: dict) -> dict:
    answer = {key: finding.get(key) for key in FINDING_FIELDS}
    answer['details'] = answer['details'] or {}
    # Older scans did not store which check it was, but the kind of finding tells.
    answer['check'] = answer['details'].get('check') or older_scans.CHECK_OF.get(finding.get('finding_type'))
    if finding.get('rule_matches'):
        answer['rule_matches'] = finding['rule_matches']
    return answer


def worth_retrying(scan: dict) -> bool:
    if scan.get('status') == 'failed':
        return True
    return scan.get('status') == 'completed' and any(
        check.get('can_retry') for check in failed_checks(stored_result(scan).get('checks')))


def can_retry(scan: dict, files: list[dict] | None) -> bool:
    return worth_retrying(scan) and any(
        file.get('storage_path') and os.path.isfile(file['storage_path']) for file in files or [])
