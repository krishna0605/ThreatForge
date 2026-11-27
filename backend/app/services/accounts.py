"""What a sign-in needs from Supabase: who someone is, and what their account allows.

Both come over connections that stay open, because opening one takes longer than the question.
"""
import base64
import binascii
import json
import os
from dataclasses import dataclass

import httpx

from . import allowlist
from ..models.user import UserModel
from ..supabase_client import KEEP_OPEN, supabase

# One request answers everything that decides whether a person may come in.
COLUMNS = '*, security_preferences(*), ip_whitelist(cidr_range)'

_auth = httpx.Client(timeout=httpx.Timeout(15, connect=5), limits=KEEP_OPEN)


class Refused(Exception):
    """Supabase does not accept this password or token."""

    def __init__(self, message: str = '', status: int = 401):
        super().__init__(message)
        self.status = status


@dataclass
class Account:
    user: UserModel
    preferences: dict
    networks: list[dict]

    def allows(self, address: str | None) -> bool:
        return not self.preferences.get('ip_whitelist_enabled') or allowlist.covers(self.networks, address)

    def asks_for_code(self, with_google: bool = False) -> bool:
        """Google has checked the person already, so the code is only asked for if they want it."""
        return self.user.mfa_enabled and (not with_google or self.preferences.get('google_second_step', False))


def find(**wanted: str) -> Account | None:
    """The account with this id or email."""
    (column, value), = wanted.items()
    rows = supabase.table('profiles').select(COLUMNS).eq(column, value).limit(1).execute().data
    if not rows:
        return None
    row = dict(rows[0])
    preferences, networks = row.pop('security_preferences', None), row.pop('ip_whitelist', None)
    if isinstance(preferences, list):
        preferences = preferences[0] if preferences else None
    return Account(UserModel.from_dict(row), preferences or {}, networks or [])


def _ask(method: str, path: str, body: dict | None = None, token: str = '') -> dict:
    key = os.environ.get('SUPABASE_SERVICE_KEY', '')
    answer = _auth.request(
        method, f"{os.environ.get('SUPABASE_URL', '').rstrip('/')}/auth/v1/{path}", json=body,
        headers={'apikey': key, 'Authorization': f'Bearer {token or key}'})
    if 400 <= answer.status_code < 500:
        try:
            said = answer.json()
        except ValueError:
            said = {}
        raise Refused(said.get('msg') or said.get('message') or '', answer.status_code)
    answer.raise_for_status()
    return answer.json() if answer.content else {}


def check_password(email: str, password: str) -> str:
    """The id of the person this password belongs to."""
    return _ask('POST', 'token?grant_type=password', {'email': email, 'password': password})['user']['id']


def owner_of(token: str) -> dict:
    """The person a Supabase token was made for. Supabase checks the token."""
    return _ask('GET', 'user', token=token)


def set_password(token: str, password: str) -> str:
    """Save a new password with the token from a reset link, and return the id of its owner."""
    return _ask('PUT', 'user', {'password': password}, token)['id']


def claims(token: str) -> dict:
    """What a token says about itself. Nothing in it counts until Supabase has accepted the token."""
    try:
        part = token.split('.')[1]
        said = json.loads(base64.urlsafe_b64decode(part + '=' * (-len(part) % 4)))
    except (IndexError, ValueError, binascii.Error):
        return {}
    return said if isinstance(said, dict) else {}


def is_from_google(token: str) -> bool:
    """Whether a token comes from a sign-in with Google.

    Supabase hands out the same kind of token for a password. Without this, a stolen password
    would be enough to get around the code from the app.
    """
    said = claims(token)
    methods = said.get('amr')
    methods = methods if isinstance(methods, list) else []
    used = {step.get('method') for step in methods if isinstance(step, dict)}
    about = said.get('app_metadata')
    providers = about.get('providers') if isinstance(about, dict) else None
    return used == {'oauth'} and 'google' in (providers or [])
