"""Security settings: password, second step, sessions, allowlist and activity."""
import logging
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt, jwt_required

from ..extensions import limiter
from ..schemas.security import (
    AddNetworkSchema, ChangePasswordSchema, SecondStepSchema, UpdatePreferencesSchema,
)
from ..services import activity, allowlist, sessions
from ..services.auth_service import token_session
from ..services.second_step import accepts
from ..supabase_client import supabase, user_auth
from ..utils.auth import get_current_user_id
from ..utils.crypto import CryptoError
from ..utils.validation import validate_json

logger = logging.getLogger('threatforge.security')

security_bp = Blueprint('security', __name__)

MOST_NETWORKS = 20
DEFAULTS = {
    'session_timeout_enabled': False, 'session_timeout_minutes': 30, 'ip_whitelist_enabled': False,
    'google_second_step': False,
}

# The first match wins, because browsers also name the ones they are related to.
BROWSERS = (('edg', 'Edge'), ('opr/', 'Opera'), ('firefox/', 'Firefox'), ('fxios/', 'Firefox'),
            ('chrome/', 'Chrome'), ('crios/', 'Chrome'), ('safari/', 'Safari'))
SYSTEMS = (('iphone', 'iPhone'), ('ipad', 'iPad'), ('android', 'Android'), ('windows', 'Windows'),
           ('mac os', 'macOS'), ('macintosh', 'macOS'), ('cros', 'ChromeOS'), ('linux', 'Linux'))


def parse_user_agent(text: str) -> dict:
    """The browser and system named in a User-Agent header."""
    text = (text or '').lower()

    def named(options, otherwise):
        return next((name for sign, name in options if sign in text), otherwise)
    return {'browser': named(BROWSERS, 'Unknown browser'), 'os': named(SYSTEMS, 'unknown system')}


def _end_sessions(sessions: list[dict]):
    for session in sessions:
        supabase.table('user_sessions').update({'is_revoked': True}).eq('id', session['id']).execute()
        revoke_token(session['token_jti'])


def _open_sessions(user_id: str) -> list[dict]:
    return supabase.table('user_sessions').select('*').eq('user_id', user_id).eq('is_revoked', False) \
        .order('last_active_at', desc=True).execute().data or []


def _end_other_sessions(user_id: str) -> int:
    current = token_session(get_jwt())
    others = [session for session in _open_sessions(user_id) if session['token_jti'] != current]
    _end_sessions(others)
    return len(others)


@security_bp.route('/auth/change-password', methods=['PUT'])
@jwt_required()
@limiter.limit('5/minute')
@validate_json(ChangePasswordSchema)
def change_password():
    """Change the password and sign out every other device."""
    user_id = get_current_user_id()
    wanted = request.validated_data
    if wanted.current_password == wanted.new_password:
        return jsonify({'error': 'The new password is the same as the current one.'}), 400

    profile = supabase.table('profiles').select('email').eq('id', user_id).limit(1).execute().data
    if not profile:
        return jsonify({'error': 'Account not found.'}), 404
    try:
        user_auth().sign_in_with_password({'email': profile[0]['email'], 'password': wanted.current_password})
    except Exception:
        # Not 401: that would sign the person out of the app.
        return jsonify({'error': 'The current password is not correct.'}), 400

    supabase.auth.admin.update_user_by_id(user_id, {'password': wanted.new_password})
    ended = _end_other_sessions(user_id)
    activity.record(user_id, 'password_changed', details={'signed_out': ended})
    return jsonify({'message': 'Password changed', 'signed_out': ended}), 200


@security_bp.route('/auth/mfa/disable', methods=['POST'])
@jwt_required()
@limiter.limit('10/minute')
@validate_json(SecondStepSchema)
def mfa_disable():
    """Turn the second step off. Takes a code from the app or a recovery code."""
    user_id = get_current_user_id()
    rows = supabase.table('profiles').select('mfa_enabled, mfa_secret, recovery_codes') \
        .eq('id', user_id).limit(1).execute().data
    if not rows or not rows[0].get('mfa_enabled'):
        return jsonify({'error': 'The second step is already off.'}), 400
    try:
        correct, _ = accepts(
            request.validated_data.totp_code, rows[0]['mfa_secret'], rows[0].get('recovery_codes'))
    except CryptoError:
        logger.error('The second step of an account cannot be read')
        return jsonify({'error': 'Codes cannot be checked right now. Please try again later.'}), 503
    if not correct:
        return jsonify({'error': 'This code is not correct.'}), 400

    supabase.table('profiles').update({'mfa_enabled': False, 'mfa_secret': None, 'recovery_codes': None}) \
        .eq('id', user_id).execute()
    activity.record(user_id, 'mfa_disabled')
    return jsonify({'message': 'Second step turned off'}), 200


@security_bp.route('/security/sessions', methods=['GET'])
@jwt_required()
def get_sessions():
    """The devices that are signed in, the most recently used one first."""
    current = token_session(get_jwt())
    return jsonify({'sessions': [{
        **{name: session.get(name) for name in ('id', 'browser', 'os', 'ip_address', 'last_active_at', 'created_at')},
        'is_current': session['token_jti'] == current,
    } for session in _open_sessions(get_current_user_id())[:50]]}), 200


@security_bp.route('/security/sessions', methods=['DELETE'])
@jwt_required()
def end_other_sessions():
    """Sign out every device except this one."""
    user_id = get_current_user_id()
    ended = _end_other_sessions(user_id)
    if ended:
        activity.record(user_id, 'sessions_ended', 'session', details={'signed_out': ended})
    return jsonify({'message': 'Other devices signed out', 'signed_out': ended}), 200


@security_bp.route('/security/sessions/<uuid:session_id>', methods=['DELETE'])
@jwt_required()
def end_session(session_id):
    """Sign out one device."""
    user_id = get_current_user_id()
    session = next((item for item in _open_sessions(user_id) if item['id'] == str(session_id)), None)
    if not session:
        return jsonify({'error': 'This device is already signed out.'}), 404
    if session['token_jti'] == token_session(get_jwt()):
        return jsonify({'error': 'This is the device you are using. Use Sign out instead.'}), 400
    _end_sessions([session])
    activity.record(user_id, 'session_ended', 'session', str(session_id),
                    {'browser': session.get('browser'), 'os': session.get('os')})
    return jsonify({'message': 'Device signed out'}), 200


def _preferences(user_id: str) -> dict | None:
    """What this person has chosen, or None when they never changed anything."""
    rows = supabase.table('security_preferences').select(', '.join(DEFAULTS)) \
        .eq('user_id', user_id).limit(1).execute().data
    return {name: rows[0].get(name, value) for name, value in DEFAULTS.items()} if rows else None


@security_bp.route('/security/preferences', methods=['GET'])
@jwt_required()
def get_preferences():
    return jsonify(_preferences(get_current_user_id()) or DEFAULTS), 200


@security_bp.route('/security/preferences', methods=['PUT'])
@jwt_required()
@validate_json(UpdatePreferencesSchema)
def update_preferences():
    """Change some of the preferences and return all of them."""
    user_id = get_current_user_id()
    changes = request.validated_data.model_dump(exclude_none=True)
    current = _preferences(user_id) or DEFAULTS
    if changes.get('ip_whitelist_enabled') and not allowlist.covers(allowlist.networks(user_id), request.remote_addr):
        return jsonify({
            'error': 'Add the address you are using now first. Otherwise you could not sign in again.',
        }), 400

    preferences = {**current, **changes}
    if preferences != current:
        supabase.table('security_preferences').upsert({
            'user_id': user_id, **preferences, 'updated_at': datetime.now(timezone.utc).isoformat(),
        }).execute()
        activity.record(user_id, 'preferences_changed', details=changes)
    return jsonify(preferences), 200


@security_bp.route('/security/allowlist', methods=['GET'])
@jwt_required()
def get_allowlist():
    """The allowed networks, and whether they include the address of this request."""
    user_id = get_current_user_id()
    entries = allowlist.networks(user_id)
    return jsonify({
        'enabled': allowlist.is_on(user_id),
        'entries': entries,
        'your_address': request.remote_addr,
        'covers_you': allowlist.covers(entries, request.remote_addr),
    }), 200


@security_bp.route('/security/allowlist', methods=['POST'])
@jwt_required()
@validate_json(AddNetworkSchema)
def add_network():
    """Allow one address or a whole network."""
    user_id = get_current_user_id()
    wanted = request.validated_data
    entries = allowlist.networks(user_id)
    if any(entry['cidr_range'] == wanted.network for entry in entries):
        return jsonify({'error': 'This network is already on the list.'}), 400
    if len(entries) >= MOST_NETWORKS:
        return jsonify({'error': f'The list can hold {MOST_NETWORKS} networks.'}), 400
    entry = supabase.table('ip_whitelist').insert({
        'user_id': user_id, 'cidr_range': wanted.network, 'label': wanted.label,
    }).execute().data[0]
    activity.record(user_id, 'network_allowed', 'allowlist', entry.get('id'), {'network': wanted.network})
    return jsonify({'entry': {name: entry.get(name) for name in ('id', 'cidr_range', 'label', 'created_at')}}), 201


@security_bp.route('/security/allowlist/<uuid:entry_id>', methods=['DELETE'])
@jwt_required()
def remove_network(entry_id):
    """Take a network off the list, unless that would lock this person out."""
    user_id = get_current_user_id()
    entries = allowlist.networks(user_id)
    gone = next((entry for entry in entries if entry['id'] == str(entry_id)), None)
    if not gone:
        return jsonify({'error': 'This network is not on the list any more.'}), 404
    left = [entry for entry in entries if entry is not gone]
    if allowlist.is_on(user_id) and not allowlist.covers(left, request.remote_addr):
        return jsonify({'error': 'You are using this network now. Turn the allowlist off before removing it.'}), 400
    supabase.table('ip_whitelist').delete().eq('id', str(entry_id)).eq('user_id', user_id).execute()
    activity.record(user_id, 'network_removed', 'allowlist', str(entry_id), {'network': gone['cidr_range']})
    return jsonify({'message': 'Network removed'}), 200


@security_bp.route('/security/activity', methods=['GET'])
@jwt_required()
def get_activity():
    """What happened in this account, newest first."""
    before = request.args.get('before')
    if before:
        try:
            datetime.fromisoformat(before)
        except ValueError:
            return jsonify({'error': 'Unknown place in the list.'}), 400
    return jsonify(activity.recent(get_current_user_id(), before)), 200
