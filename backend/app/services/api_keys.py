"""API keys let a program scan files for a person without knowing their password."""
import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone

from ..supabase_client import supabase

logger = logging.getLogger('threatforge.api_keys')

PREFIX = 'tf_sk_'
SHOWN_CHARACTERS = len(PREFIX) + 6
MOST_KEYS = 5
NOTE_USE_EVERY = timedelta(minutes=1)
PUBLIC_COLUMNS = 'id, label, key_prefix, created_at, last_used_at, expires_at'


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def _time(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None


def list_keys(user_id: str) -> list[dict]:
    return supabase.table('api_keys').select(PUBLIC_COLUMNS) \
        .eq('user_id', user_id).order('created_at', desc=True).execute().data or []


def create_key(user_id: str, label: str, days: int | None = None) -> dict:
    """Returns the stored key together with its secret, which is not kept anywhere."""
    secret = PREFIX + secrets.token_hex(24)
    row = supabase.table('api_keys').insert({
        'user_id': user_id,
        'label': label,
        'key_hash': _hash(secret),
        'key_prefix': secret[:SHOWN_CHARACTERS],
        'expires_at': (datetime.now(timezone.utc) + timedelta(days=days)).isoformat() if days else None,
    }).execute().data[0]
    return {**{name: row.get(name) for name in PUBLIC_COLUMNS.split(', ')}, 'secret': secret}


def delete_key(user_id: str, key_id: str) -> dict | None:
    """Returns the deleted key, or None when this person has no such key."""
    gone = supabase.table('api_keys').delete().eq('id', key_id).eq('user_id', user_id).execute().data
    return gone[0] if gone else None


def owner_of(key: str) -> str | None:
    """The person a key belongs to, or None when it is unknown or has expired."""
    if not key.startswith(PREFIX):
        return None
    rows = supabase.table('api_keys').select('id, user_id, last_used_at, expires_at') \
        .eq('key_hash', _hash(key)).limit(1).execute().data
    if not rows:
        return None
    row, now = rows[0], datetime.now(timezone.utc)
    ends, used = _time(row.get('expires_at')), _time(row.get('last_used_at'))
    if ends and ends <= now:
        return None
    if not used or now - used > NOTE_USE_EVERY:
        try:
            supabase.table('api_keys').update({'last_used_at': now.isoformat()}).eq('id', row['id']).execute()
        except Exception:
            logger.exception('Could not note that a key was used')
    return row['user_id']
