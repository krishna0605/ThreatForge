"""Finds and counts scans for the lists, the reports and the dashboard."""
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from functools import partial

from ..supabase_client import supabase
from .scan_results import has_result_columns, list_columns, summary
from .together import together
from .verdict import INCOMPLETE, MALICIOUS, SERIOUS, SUSPICIOUS, VERDICTS

PAGE = 1000  # the most rows the database returns at once
NOBODY = str(uuid.UUID(int=0))
NEED_A_LOOK = (SUSPICIOUS, MALICIOUS, INCOMPLETE)
SHOW = ('all', 'running', 'failed', 'finished', 'to_review', 'reviewed', *VERDICTS)
SORT = {'newest': ('created_at', True), 'oldest': ('created_at', False), 'score': ('score', True)}


def _places() -> dict[str, str]:
    """Where the result of a scan is kept, with and without migration 0004."""
    if has_result_columns():
        return {'verdict': 'verdict', 'reviewed_at': 'reviewed_at', 'score': 'score'}
    return {
        'verdict': 'options->result->>verdict',
        'reviewed_at': 'options->review->>at',
        'score': 'options->result->score',
    }


def _show(query, show: str):
    at = _places()
    if show == 'running':
        return query.in_('status', ['queued', 'running'])
    if show == 'failed':
        return query.eq('status', 'failed')
    if show != 'all':
        query = query.eq('status', 'completed')
    if show in VERDICTS:
        return query.eq(at['verdict'], show)
    if show == 'to_review':
        return query.in_(at['verdict'], list(NEED_A_LOOK)).is_(at['reviewed_at'], 'null')
    if show == 'reviewed':
        return query.not_.is_(at['reviewed_at'], 'null')
    return query


def _find(query, text: str):
    """Search by scan number, by the start of a SHA-256 value, or by part of the file name."""
    text = text.strip()
    try:
        return query.eq('id', str(uuid.UUID(text)))
    except ValueError:
        pass
    if re.fullmatch(r'[0-9a-fA-F]{12,64}', text):
        return query.like('scan_files.file_hash_sha256', f'{text.lower()}%')
    # File names are stored with only these characters, and spaces as `_`.
    name = re.sub(r'[^A-Za-z0-9._-]', '', re.sub(r'\s+', '_', text))
    if not name:
        return query.eq('id', NOBODY)
    name = name.replace('_', r'\_')  # on its own, `_` stands for any letter
    return query.ilike('scan_files.filename', f'%{name}%')


def search(user_id: str, text: str = '', show: str = 'all', days: int | None = None,
           sort: str = 'newest', page: int = 1, per_page: int = 10) -> tuple[list[dict], int]:
    """One page of scans, and how many there are in all."""
    files = 'scan_files!inner' if text.strip() else 'scan_files'
    query = supabase.table('scans').select(f'{list_columns()},{files}(filename,file_size)', count='exact') \
        .eq('user_id', user_id)
    query = _show(query, show if show in SHOW else 'all')
    if text.strip():
        query = _find(query, text)
    if days:
        query = query.gte('created_at', (datetime.now(timezone.utc) - timedelta(days=days)).isoformat())
    column, down = SORT.get(sort, SORT['newest'])
    query = query.order(_places().get(column, column), desc=down, nullsfirst=False)
    if column != 'created_at':
        query = query.order('created_at', desc=True)
    start = (page - 1) * per_page
    result = query.range(start, start + per_page - 1).execute()
    rows = []
    for scan in result.data or []:
        file = (scan.get('scan_files') or [{}])[0]
        rows.append({**summary(scan), 'filename': file.get('filename'), 'file_size': file.get('file_size')})
    return rows, result.count if result.count is not None else len(rows)


def pagination(page: int, per_page: int, total: int) -> dict:
    return {
        'page': page, 'per_page': per_page, 'total': total,
        'pages': (total + per_page - 1) // per_page,
        'has_next': page * per_page < total, 'has_prev': page > 1,
    }


def _all_rows(ask) -> list[dict]:
    """Every row, however many there are. `ask` starts the query, which must count and have a fixed order."""
    def page(start: int):
        return ask().range(start, start + PAGE - 1).execute()

    first = page(0)
    rows = first.data or []
    for more in together(*(partial(page, start) for start in range(PAGE, first.count or 0, PAGE))):
        rows += more.data or []
    return rows


def overview(user_id: str, offset_minutes: int = 0) -> dict:
    """The dashboard's numbers, all counted from real scans.

    `offset_minutes` is how far the reader's clock is ahead of UTC, so that days begin at
    their midnight.
    """
    at = _places()
    names = ','.join(name if name == place else f'{name}:{place}' for name, place in at.items() if name != 'score')

    def scans_query():
        return supabase.table('scans').select(f'id,status,created_at,{names}', count='exact') \
            .eq('user_id', user_id).order('id')

    def findings_query():
        return supabase.table('findings').select('id,finding_type,severity,scans!inner(user_id)', count='exact') \
            .eq('scans.user_id', user_id).in_('severity', list(SERIOUS)).order('id')

    scans, findings = together(lambda: _all_rows(scans_query), lambda: _all_rows(findings_query))

    local = timedelta(minutes=offset_minutes)
    today = (datetime.now(timezone.utc) + local).date()
    days = {today - timedelta(days=back): {'scans': 0, 'flagged': 0} for back in range(6, -1, -1)}
    counts = dict.fromkeys(('total', 'running', 'failed', 'to_review', *VERDICTS), 0)
    for scan in scans:
        counts['total'] += 1
        status, verdict = scan.get('status'), scan.get('verdict')
        if status in ('queued', 'running'):
            counts['running'] += 1
        elif status == 'failed':
            counts['failed'] += 1
        elif verdict in VERDICTS:
            counts[verdict] += 1
            counts['to_review'] += verdict in NEED_A_LOOK and not scan.get('reviewed_at')
        day = days.get((datetime.fromisoformat(scan['created_at'].replace('Z', '+00:00')) + local).date())
        if day:
            day['scans'] += 1
            day['flagged'] += status == 'completed' and verdict in (SUSPICIOUS, MALICIOUS)

    found, severity = {}, dict.fromkeys(SERIOUS, 0)
    for finding in findings:
        found[finding['finding_type']] = found.get(finding['finding_type'], 0) + 1
        severity[finding['severity']] += 1
    return {
        'counts': counts,
        'activity': [{'date': day.isoformat(), **values} for day, values in days.items()],
        'found': found,
        'severity': severity,
    }


def delete_scans(user_id: str, scan_ids: list[str]) -> int:
    """Delete a person's own scans with everything that belongs to them. Returns how many there were."""
    ids = []
    for scan_id in scan_ids:
        try:
            ids.append(str(uuid.UUID(str(scan_id))))
        except ValueError:
            continue
    if not ids:
        return 0
    owned = supabase.table('scans').select('id').eq('user_id', user_id).in_('id', ids).execute().data or []
    owned_ids = [scan['id'] for scan in owned]
    if not owned_ids:
        return 0
    for file in supabase.table('scan_files').select('storage_path').in_('scan_id', owned_ids).execute().data or []:
        try:
            if file.get('storage_path'):
                os.remove(file['storage_path'])
        except OSError:
            pass
    supabase.table('scans').delete().eq('user_id', user_id).in_('id', owned_ids).execute()
    return len(owned_ids)
