"""The second step of signing in: codes from an authenticator app, and recovery codes."""
import hashlib
import hmac
import logging
import secrets
import time

import pyotp

from ..utils.crypto import CryptoDecryptionError, decrypt_data, encrypt_data
from ..utils.redis_client import get_redis_client

logger = logging.getLogger('threatforge.second_step')

RECOVERY_CODES = 10
CODE_LENGTH = 6
NEARBY_CODES = 1  # accept the code before and after, for phones whose clock is a little off
REMEMBER_SECONDS = 120  # longer than any code is accepted

_used: dict[str, float] = {}  # only for the time in which Redis does not answer


def create(email: str) -> dict:
    """A new secret with its recovery codes: once for the person, and once encrypted for storing."""
    secret = pyotp.random_base32()
    codes = [secrets.token_hex(6) for _ in range(RECOVERY_CODES)]
    return {
        'shown': {
            'secret': secret,
            'qr_uri': pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name='ThreatForge'),
            'recovery_codes': codes,
        },
        'stored': {'mfa_secret': encrypt_data(secret), 'recovery_codes': [encrypt_data(code) for code in codes]},
    }


def _read(value: str | None) -> str:
    text = decrypt_data(value) if value else None
    if not text:
        raise CryptoDecryptionError('A stored code is missing or empty')
    return text


def accepts(code: str, stored_secret: str | None,
            stored_codes: list[str] | None = None) -> tuple[bool, list[str] | None]:
    """Whether a code is right. A recovery code works once, so the ones left over come back with it."""
    code = code.replace(' ', '').lower()
    if pyotp.TOTP(_read(stored_secret)).verify(code, valid_window=NEARBY_CODES):
        return True, None
    if len(code) == CODE_LENGTH:
        return False, None
    left = [stored for stored in stored_codes or [] if not hmac.compare_digest(_read(stored), code)]
    return (True, left) if len(left) < len(stored_codes or []) else (False, None)


def first_use(user_id: str, code: str) -> bool:
    """Whether nobody has signed in with this code before. Someone who saw it cannot use it again."""
    seen = hashlib.sha256(f"{user_id}:{code.replace(' ', '').lower()}".encode()).hexdigest()
    redis = get_redis_client()
    if redis:
        try:
            return bool(redis.set(f'used_code:{seen}', '1', nx=True, ex=REMEMBER_SECONDS))
        except Exception as error:
            logger.warning('Used codes are only remembered by this process: %s', error)
    now = time.monotonic()
    for old in [key for key, until in _used.items() if until < now]:
        del _used[old]
    if seen in _used:
        return False
    _used[seen] = now + REMEMBER_SECONDS
    return True
