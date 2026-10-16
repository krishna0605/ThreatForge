"""Who is asking: a signed-in person, or a program with one of their API keys."""
from functools import wraps
import logging

from flask import g, jsonify, request
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from ..services import allowlist, api_keys

logger = logging.getLogger('threatforge.auth_utils')

KEY_HEADER = 'X-API-Key'


def person_or_key(view):
    """Opens an endpoint to API keys as well. Everything else needs a signed-in person."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        key = request.headers.get(KEY_HEADER)
        if key is None:
            verify_jwt_in_request()
            return view(*args, **kwargs)
        owner = api_keys.owner_of(key.strip())
        if not owner:
            return jsonify({'error': 'This API key does not exist, has expired or was deleted.'}), 401
        if allowlist.refuses(owner, request.remote_addr):
            logger.warning('An API key was used from an address outside the allowlist')
            return jsonify({'error': 'This account does not allow requests from your address.'}), 403
        g.user_id = owner
        return view(*args, **kwargs)
    return wrapper


def get_current_user_id() -> str | None:
    """The person behind this request, set by `person_or_key` or read from the access token."""
    if getattr(g, 'user_id', None):
        return g.user_id
    try:
        verify_jwt_in_request(optional=True)
        return get_jwt_identity()
    except Exception:
        return None
