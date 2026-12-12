"""The record of what happened in an account: sign-ins, changed settings, keys and scans."""
import logging

from flask import request

from ..supabase_client import supabase
from .together import together

logger = logging.getLogger('threatforge.activity')


def record(user_id: str, action: str, resource_type: str | None = None,
           resource_id: str | None = None, details: dict | None = None):
    """Security changes are kept apart from everyday activity. A failure here stops nothing."""
    try:
        supabase.table('audit_logs').insert({
            'user_id': user_id,
            'action': action,
            'resource_type': resource_type,
            'resource_id': resource_id,
            'details': details or {},
            'ip_address': request.remote_addr,
        }).execute()
    except Exception:
        logger.exception('Could not record %s', action)


def recent(user_id: str, before: str | None = None, limit: int = 25) -> dict:
    """One page of both records together, newest first. `next` is where the following page starts."""
    def rows(table: str, details: str) -> list[dict]:
        columns = f'id, action, resource_type, resource_id, {details}, ip_address, created_at'
        query = supabase.table(table).select(columns).eq('user_id', user_id)
        if before:
            query = query.lt('created_at', before)
        found = query.order('created_at', desc=True).limit(limit + 1).execute().data or []
        for row in found:
            row['details'] = row.pop(details, None) or {}
        return found

    signed, done = together(lambda: rows('audit_logs', 'details'), lambda: rows('activity_logs', 'metadata'))
    entries = signed + done
    entries.sort(key=lambda row: row['created_at'], reverse=True)
    page = entries[:limit]
    return {'entries': page, 'next': page[-1]['created_at'] if len(entries) > limit else None}
