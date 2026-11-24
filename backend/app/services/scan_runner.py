"""Background scan execution helpers."""
import logging
import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from functools import partial

from flask import current_app

from ..models.finding import FindingModel, RuleMatchModel
from ..supabase_client import supabase
from . import scan_progress
from .notifications import notify_scan_finished
from .scan_checks import CheckFailed, failed_checks
from .scan_results import result_changes
from .scanner import ScanOrchestrator
from .verdict import SERIOUS, WORST_FIRST, threat_level

logger = logging.getLogger('threatforge.scan_runner')


REQUIRED_JOB_FIELDS = ('scan_id', 'scan_file_id', 'user_id', 'file_path', 'filename')
FINDING_KEYS = ('finding_type', 'severity', 'title', 'description', 'confidence', 'details', 'remediation')


def _mark_failed(scan_id: str):
    try:
        supabase.table('scans').update({
            'status': 'failed',
            'completed_at': datetime.now(timezone.utc).isoformat(),
        }).eq('id', scan_id).execute()
    except Exception:
        logger.exception("Could not mark scan %s as failed", scan_id)


def remove_upload(file_path: str | None):
    """Delete an uploaded sample once it is no longer needed."""
    if not file_path:
        return
    try:
        os.remove(file_path)
    except FileNotFoundError:
        pass
    except OSError as e:
        logger.warning("Could not remove upload %s: %s", file_path, e)


def perform_scan_job(job: dict):
    """Run a queued scan and persist its results."""
    if not isinstance(job, dict):
        logger.error("Discarding scan job that is not a dict: %r", job)
        return
    missing = [field for field in REQUIRED_JOB_FIELDS if not job.get(field)]
    if missing:
        logger.error("Discarding scan job missing %s", ", ".join(missing))
        if job.get('scan_id'):
            _mark_failed(job['scan_id'])
        remove_upload(job.get('file_path'))
        return

    keep_file = False
    try:
        keep_file = _run_scan(job)
    finally:
        # A sample is deleted as soon as it is not needed. When a check failed for a reason
        # that may pass, it stays for up to an hour so the scan can be tried again.
        if not keep_file:
            remove_upload(job['file_path'])


def is_finished(scan_id: str) -> bool:
    rows = supabase.table('scans').select('status').eq('id', scan_id).limit(1).execute().data
    return not rows or rows[0]['status'] not in ('queued', 'running')


def give_up(job: dict):
    """Mark a scan as failed and delete its file."""
    _mark_failed(job['scan_id'])
    remove_upload(job.get('file_path'))


def _load_rules(user_id: str, ruleset: str | None) -> list[dict]:
    try:
        query = supabase.table('yara_rules').select('id, name, rule_content, category, severity, is_builtin') \
            .eq('is_enabled', True) \
            .or_(f"user_id.eq.{user_id},is_builtin.eq.true")
        if ruleset in ('builtin', 'mine'):
            query = query.eq('is_builtin', ruleset == 'builtin')
        elif ruleset and ruleset != 'all':
            query = query.eq('category', ruleset)
        rows = query.execute().data or []
    except Exception as error:
        logger.exception("Could not load the detection rules")
        raise CheckFailed('The detection rules could not be loaded.') from error
    return [{**row, 'content': row['rule_content']} for row in rows]


def _save_findings(scan_id: str, scan_file_id: str, findings: list[dict]):
    rows, rule_rows = [], []
    for finding in findings:
        finding_id = uuid.uuid4()
        rows.append(FindingModel(
            id=finding_id,
            scan_id=uuid.UUID(scan_id),
            scan_file_id=uuid.UUID(scan_file_id),
            detected_at=datetime.now(timezone.utc),
            **{key: finding[key] for key in FINDING_KEYS if key in finding},
        ).to_dict(exclude={'rule_matches'}))
        match = finding.get('details', {}).get('match')
        if finding['finding_type'] == 'yara' and match:
            rule_rows.append(RuleMatchModel(
                id=uuid.uuid4(),
                finding_id=finding_id,
                rule_id=match.get('rule_id'),
                rule_name=match['rule_name'],
                matched_strings=match.get('matched_strings') or [],
            ).to_dict())
    if rows:
        supabase.table('findings').insert(rows).execute()
    if rule_rows:
        supabase.table('rule_matches').insert(rule_rows).execute()


def _run_scan(job: dict) -> bool:
    """Scan the file and store the result. Returns whether the file is worth keeping for a retry."""
    scan_id = job['scan_id']
    options = job.get('options') or {}
    try:
        # The database answers while the file is read, so no check waits for it.
        with ThreadPoolExecutor(max_workers=2) as beside:
            started = beside.submit(
                supabase.table('scans').update({'status': 'running'}).eq('id', scan_id).execute)
            rules = beside.submit(_load_rules, job['user_id'], options.get('yara_ruleset'))
            result = ScanOrchestrator().run_scan(
                file_path=job['file_path'],
                options=options,
                load_rules=rules.result,
                ml_service_url=current_app.config.get('ML_SERVICE_URL'),
                filename=job['filename'],
                on_progress=partial(scan_progress.store, scan_id),
            )
            started.result()
            findings = result['findings']
            threats = sum(1 for finding in findings if finding['severity'] in SERIOUS)

            described = beside.submit(supabase.table('scan_files').update({
                'file_hash_sha256': result['metadata'].get('sha256'),
                'mime_type': result['metadata'].get('mime_type'),
                'entropy': result['entropy'],
            }).eq('id', job['scan_file_id']).execute)
            if job.get('retry'):
                supabase.table('findings').delete().eq('scan_id', scan_id).execute()
            _save_findings(scan_id, job['scan_file_id'], findings)
            described.result()
        supabase.table('scans').update({
            'status': 'completed',
            'threats_found': threats,
            'duration_seconds': result['duration_seconds'],
            'completed_at': datetime.now(timezone.utc).isoformat(),
            **result_changes(result, options),
        }).eq('id', scan_id).execute()
    except Exception:
        logger.exception("Scan %s could not be finished", scan_id)
        _mark_failed(scan_id)
        return True
    finally:
        scan_progress.forget(scan_id)

    _tell_the_user(job, result, threats)
    return any(check['can_retry'] for check in failed_checks(result['checks']))


def _tell_the_user(job: dict, result: dict, threats: int):
    """Add the activity entry and notifications. The scan is already saved if this fails."""
    try:
        supabase.table('activity_logs').insert({
            'user_id': job['user_id'],
            'action': 'scan_completed',
            'resource_type': 'scan',
            'resource_id': job['scan_id'],
            'metadata': {'filename': job['filename'], 'threats': threats, 'verdict': result['verdict']},
            'ip_address': job.get('ip_address'),
        }).execute()

        findings = sorted(result['findings'], key=lambda finding: WORST_FIRST.index(finding['severity']))
        notify_scan_finished(job['user_id'], job['scan_id'], job['filename'], threat_level(result), findings)
    except Exception:
        logger.warning("Could not send the notifications for scan %s", job['scan_id'], exc_info=True)
