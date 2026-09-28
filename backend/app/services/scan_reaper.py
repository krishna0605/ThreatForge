"""Fail scans that were orphaned in `queued` or `running`.

A scan job is removed from the queue before it runs, so a deploy, an
out-of-memory kill or a crash mid-scan leaves its row stuck forever.
The queue worker calls `reap_stale_scans` at boot and then periodically.
"""
import logging
import os
import re
import time
from datetime import datetime, timedelta, timezone

from ..supabase_client import supabase
from .scan_runner import remove_upload

logger = logging.getLogger('threatforge.scan_reaper')

# Uploads are named after their scan, so nothing else in the folder is ever touched.
UPLOAD_NAME = re.compile(r'[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}_')

DEFAULT_STALE_MINUTES = 30
KEEP_UPLOADS_MINUTES = 60


def stale_after_minutes() -> int:
    try:
        return max(int(os.getenv('SCAN_STALE_MINUTES', DEFAULT_STALE_MINUTES)), 1)
    except ValueError:
        return DEFAULT_STALE_MINUTES


def reap_stale_scans(now: datetime | None = None) -> int:
    """Mark scans older than the stale window that never finished as failed.

    Returns how many scans were reaped. Safe to run from several workers at
    once: the update only touches rows still in queued/running.
    """
    now = now or datetime.now(timezone.utc)
    cutoff = (now - timedelta(minutes=stale_after_minutes())).isoformat()
    try:
        stale = (
            supabase.table('scans')
            .select('id, options')
            .in_('status', ['queued', 'running'])
            .lt('created_at', cutoff)
            .execute()
            .data
            or []
        )
        # A scan that was tried again keeps its first date, so look at when it was restarted.
        scan_ids = [
            row['id'] for row in stale
            if row.get('id') and ((row.get('options') or {}).get('restarted_at') or '') < cutoff
        ]
        if not scan_ids:
            return 0

        supabase.table('scans').update({
            'status': 'failed',
            'completed_at': now.isoformat(),
        }).in_('id', scan_ids).in_('status', ['queued', 'running']).execute()

        logger.warning("Marked %d stale scan(s) as failed", len(scan_ids))
        return len(scan_ids)
    except Exception:
        logger.exception("Stale scan reaper failed")
        return 0


def remove_old_uploads(folder: str | None, now: float | None = None) -> int:
    """Delete uploads that were kept for a retry nobody asked for. Returns how many."""
    if not folder or not os.path.isdir(folder):
        return 0
    # Never shorter than the time a scan may take, so a file in use is safe.
    keep_minutes = max(KEEP_UPLOADS_MINUTES, 2 * stale_after_minutes())
    oldest = (now or time.time()) - keep_minutes * 60
    removed = 0
    with os.scandir(folder) as entries:
        for entry in entries:
            if UPLOAD_NAME.match(entry.name) and entry.is_file(follow_symlinks=False) \
                    and entry.stat().st_mtime < oldest:
                remove_upload(entry.path)
                removed += 1
    if removed:
        logger.info("Removed %d upload(s) that were kept for a retry", removed)
    return removed
