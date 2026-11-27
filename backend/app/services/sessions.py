"""The devices an account is signed in on."""
from ..supabase_client import supabase
from .auth_service import revoke_token


def open_sessions(user_id: str) -> list[dict]:
    """The most recently used one first."""
    return supabase.table('user_sessions').select('*').eq('user_id', user_id).eq('is_revoked', False) \
        .order('last_active_at', desc=True).execute().data or []


def end(sessions: list[dict]) -> int:
    if sessions:
        supabase.table('user_sessions').update({'is_revoked': True}) \
            .in_('id', [session['id'] for session in sessions]).execute()
    for session in sessions:
        revoke_token(session['token_jti'])
    return len(sessions)


def end_all(user_id: str, but: str | None = None) -> int:
    """Sign out every device, or every one but the given session. Returns how many that were."""
    return end([session for session in open_sessions(user_id) if session['token_jti'] != but])
