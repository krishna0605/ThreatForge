"""Auth Endpoints — Supabase Implementation"""
import hmac
import os

from flask import g, jsonify, request
from flask_jwt_extended import (
    create_access_token, create_refresh_token,
    jwt_required, get_jwt_identity, get_jwt
)
from werkzeug.security import generate_password_hash
import pyotp
import requests
import uuid
import logging
import threading
from datetime import timedelta

from supabase import AuthApiError

from . import api_bp
from ..extensions import limiter
from ..supabase_client import supabase, user_auth
from ..models.user import UserModel
from .security import parse_user_agent
from ..services.auth_service import revoke_token, token_session
from ..utils.responses import success_response, error_response
from ..utils.auth import get_current_user_id
from ..utils.crypto import (
    CryptoConfigurationError,
    CryptoDecryptionError,
    decrypt_data,
    encrypt_data,
)
from ..utils.validation import validate_json
from ..schemas.auth import LoginSchema, SignupSchema, ForgotPasswordSchema, MFASchema, GoogleAuthSchema

logger = logging.getLogger('threatforge.auth')
MFA_LOGIN_PURPOSE = 'mfa_login'
MFA_LOGIN_TOKEN_TTL = timedelta(minutes=5)
MFA_UNAVAILABLE_MESSAGE = (
    'MFA verification is temporarily unavailable. Retry shortly or contact support.'
)
SIGN_IN_UNAVAILABLE_MESSAGE = 'Sign-in is temporarily unavailable. Please try again shortly.'


def create_mfa_login_token(user_id: str) -> str:
    """Create a short-lived token that can only complete an MFA login."""
    return create_access_token(
        identity=str(user_id),
        expires_delta=MFA_LOGIN_TOKEN_TTL,
        additional_claims={'purpose': MFA_LOGIN_PURPOSE},
    )


def record_mfa_unavailable(user_id: str, reason: str) -> None:
    """Record an MFA operational failure without logging secret material."""
    correlation_id = getattr(g, 'correlation_id', None)
    logger.error(
        "mfa_verification_unavailable user_id=%s correlation_id=%s reason=%s",
        user_id,
        correlation_id,
        reason,
    )
    try:
        supabase.table('activity_logs').insert({
            'user_id': str(user_id),
            'action': 'mfa_verification_unavailable',
            'metadata': {
                'failure_category': reason,
                'correlation_id': correlation_id,
            },
            'ip_address': request.remote_addr,
        }).execute()
    except Exception as exc:
        logger.error(
            "mfa_verification_unavailable_audit_failed user_id=%s error_type=%s",
            user_id,
            type(exc).__name__,
        )

# --- Helper to get user by email ---


def get_user_by_email(email: str) -> UserModel | None:
    try:
        response = supabase.table('profiles').select('*').eq('email', email).limit(1).execute()
        if response.data:
            return UserModel.from_dict(response.data[0])
        return None
    except Exception as e:
        logger.error("Supabase Error (get_user_by_email): %s", e)
        return None

# --- Helper to get user by ID ---


def get_user_by_id(user_id: str) -> UserModel | None:
    try:
        response = supabase.table('profiles').select('*').eq('id', user_id).limit(1).execute()
        if response.data:
            return UserModel.from_dict(response.data[0])
        return None
    except Exception as e:
        logger.error("Supabase Error (get_user_by_id): %s", e)
        return None


@api_bp.route('/auth/signup', methods=['POST'])
@limiter.limit("5/minute")
@validate_json(SignupSchema)
def signup():
    """Register a new user."""
    data = request.validated_data

    email = data.email.lower()
    password = data.password
    display_name = data.display_name

    # Check if user exists
    existing = get_user_by_email(email)
    if existing:
        return error_response('Email already registered', 409)

    try:
        # Create Auth User to satisfy FK
        auth_response = user_auth().sign_up({
            "email": email,
            "password": password,
            "options": {
                "data": {
                    "display_name": display_name or email.split('@')[0],
                }
            }
        })

        # If auto-confirm is on, user is created.
        # Check if user is returned
        if not auth_response.user:
            # Fallback if signup requires email confirmation (dev mode usually disables this)
            return success_response(
                message='Signup successful. Please check your email to confirm.',
                status_code=201
            )

        user_id = auth_response.user.id

        # We store the password hash in profiles ONLY because we are porting legacy logic.
        # Ideally we rely solely on Supabase Auth login.
        # But to keep 'login' endpoint working as is without frontend changes for now:
        profile_update = {
             'password_hash': generate_password_hash(password),
             'display_name': display_name or email.split('@')[0],
             'role': 'analyst'
        }

        # Profiles trigger might have created the row. Let's update or upsert it.
        supabase.table('profiles').update(profile_update).eq('id', user_id).execute()

        # Fetch fresh profile
        user = get_user_by_id(user_id)

        return success_response(
            start_session(user, 'signup'), message='Account created successfully', status_code=201)

    except Exception as e:
        logger.error("Signup error: %s", e)
        return error_response('Internal server error', 500)


def record_sign_in(user_id, session, action, device, ip_address):
    """Save the session and the activity entry for a sign-in."""
    records = {
        'user_sessions': {
            'user_id': user_id,
            'token_jti': session,
            'browser': device['browser'],
            'os': device['os'],
            'ip_address': ip_address,
        },
        'activity_logs': {'user_id': user_id, 'action': action, 'ip_address': ip_address},
    }
    for table, record in records.items():
        try:
            supabase.table(table).insert(record).execute()
        except Exception as e:
            logger.error("Could not save %s for sign-in: %s", table, e)


def start_session(user, action):
    """Issue tokens for a completed sign-in and record it."""
    session = str(uuid.uuid4())
    identity = str(user.id)
    claims = {'sid': session}

    # Recording needs two database round trips; the person should not wait for it.
    threading.Thread(target=record_sign_in, daemon=True, args=(
        identity,
        session,
        action,
        parse_user_agent(request.headers.get('User-Agent', '')),
        request.remote_addr,
    )).start()

    return {
        'user': {
            'id': user.id,
            'email': user.email,
            'display_name': user.display_name,
            'role': user.role,
            'avatar_url': user.avatar_url,
            'mfa_enabled': user.mfa_enabled,
        },
        'access_token': create_access_token(identity=identity, additional_claims=claims),
        'refresh_token': create_refresh_token(identity=identity, additional_claims=claims),
    }


@api_bp.route('/auth/login', methods=['POST'])
@limiter.limit("10/minute")
@validate_json(LoginSchema)
def login():
    """Authenticate user and return JWT."""
    # HYBRID APPROACH: Try Supabase Auth first, fallback to checking hash in profiles
    data = request.validated_data

    email = data.email.lower()
    password = data.password

    try:
        # 1. Try Supabase Auth Sign In
        auth_response = user_auth().sign_in_with_password({
            "email": email,
            "password": password
        })

        if auth_response.user:
            user_id = auth_response.user.id
            user = get_user_by_id(user_id)
        else:
            # Fallback (shouldn't happen if auth succeeds)
            return error_response('Invalid email or password', 401)

    except Exception:
        # If Supabase Auth fails (e.g. wrong password), it raises exception.
        # We could implement fallback to check 'password_hash' in profiles table
        # for migrated users who passworeds aren't in Supabase Auth yet.
        # For this new setup, we assume new users.
        return error_response('Invalid email or password', 401)

    if not user:
        return error_response('User profile not found', 404)

    # Check MFA — if enabled, issue a short-lived temp token instead of full tokens.
    # The frontend will then call /auth/mfa/verify-login with the TOTP code.
    if user.mfa_enabled:
        temp_token = create_mfa_login_token(user.id)
        return success_response({
            'mfa_required': True,
            'temp_token': temp_token,
        }, message='MFA verification required')

    # Generate tokens (Flask-JWT-Extended)
    access_token = create_access_token(identity=str(user.id))
    refresh_token = create_refresh_token(identity=str(user.id))

    # Create session record with device info
    try:
        token_data = decode_token(access_token)
        jti = token_data.get('jti', str(uuid.uuid4()))
        ua_info = parse_user_agent(request.headers.get('User-Agent', ''))
        supabase.table('user_sessions').insert({
            'user_id': str(user.id),
            'token_jti': jti,
            'browser': ua_info['browser'],
            'os': ua_info['os'],
            'ip_address': request.remote_addr,
        }).execute()
    except Exception as e:
        logger.error("Session tracking error: %s", e)

    # Log activity
    supabase.table('activity_logs').insert({
        'user_id': str(user.id),
        'action': 'login',
        'ip_address': request.remote_addr
    }).execute()

    return success_response({
        'user': {
            'id': user.id,
            'email': user.email,
            'display_name': user.display_name,
            'role': user.role,
            'avatar_url': user.avatar_url,
            'mfa_enabled': user.mfa_enabled,
        },
        'access_token': access_token,
        'refresh_token': refresh_token,
    })


@api_bp.route('/auth/me', methods=['GET'])
@jwt_required()
def get_me():
    """Get current user profile."""
    user_id = get_current_user_id()
    user = get_user_by_id(user_id)

    if not user:
        return error_response('User not found', 404)

    return success_response({
        'id': user.id,
        'email': user.email,
        'display_name': user.display_name,
        'role': user.role,
        'avatar_url': user.avatar_url,
        'mfa_enabled': user.mfa_enabled,
        'created_at': user.created_at,
    })


@api_bp.route('/auth/logout', methods=['POST'])
@jwt_required()
def logout():
    """Invalidate current session."""
    user_id = get_current_user_id()
    supabase.table('activity_logs').insert({
        'user_id': user_id,
        'action': 'logout',
        'ip_address': request.remote_addr
    }).execute()

    # Revoke access token
    jti = get_jwt().get('jti')
    if jti:
        from ..services.auth_service import revoke_token
        revoke_token(jti)

    return success_response(message='Logged out successfully')


@api_bp.route('/auth/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh():
    """Refresh JWT token."""
    identity = get_jwt_identity()
    access_token = create_access_token(identity=identity)
    return success_response({'access_token': access_token})


@api_bp.route('/auth/forgot-password', methods=['POST'])
@limiter.limit("3/minute")
@validate_json(ForgotPasswordSchema)
def forgot_password():
    """Send password reset email."""
    data = request.validated_data
    email = data.email.lower()

    if email:
        try:
            supabase.auth.reset_password_email(email)
        except Exception as e:
            logger.error("Reset password error: %s", e)
            return error_response('Failed to send reset email. Please try again or contact support.', 500)

    return success_response(message='If an account exists, a password reset email has been sent')


@api_bp.route('/auth/mfa/enroll', methods=['POST'])
@jwt_required()
def mfa_enroll():
    """Enable 2FA for user. Returns TOTP secret and QR URI."""
    try:
        user_id = get_current_user_id()
        user = get_user_by_id(user_id)
        if not user:
            return error_response('User not found', 404)

        secret = pyotp.random_base32()
        totp = pyotp.TOTP(secret)
        provisioning_uri = totp.provisioning_uri(name=user.email, issuer_name='ThreatForge')

        # Encrypt secret before storing
        encrypted_secret = encrypt_data(secret)

        # Generate recovery codes (10 codes, 12 chars each)
        import secrets
        recovery_codes = [secrets.token_hex(6) for _ in range(10)]
        encrypted_recovery_codes = [encrypt_data(code) for code in recovery_codes]

        # Store secret temporarily
        supabase.table('profiles').update({
            'mfa_secret': encrypted_secret,
            'recovery_codes': encrypted_recovery_codes
        }).eq('id', str(user_id)).execute()

        return success_response({
            'secret': secret,
            'qr_uri': provisioning_uri,
            'recovery_codes': recovery_codes,
        }, message='Scan the QR code with your authenticator app, '
           'then verify with a code. Save your recovery codes safely.')
    except CryptoConfigurationError as e:
        logger.error(f"MFA enrollment failed (config issue): {e}")
        return error_response('MFA enrollment failed: encryption not configured. Contact administrator.', 500)
    except Exception as e:
        logger.error(f"MFA enrollment failed: {e}")
        return error_response('MFA enrollment failed. Please try again later.', 500)


@api_bp.route('/auth/mfa/verify', methods=['POST'])
@jwt_required()
@validate_json(MFASchema)
def mfa_verify():
    """Verify TOTP code and enable MFA."""
    user_id = 'unknown'
    try:
        user_id = get_current_user_id()
        user = get_user_by_id(user_id)
        if not user:
            return error_response('User not found', 404)

        data = request.validated_data
        totp_code = data.totp_code

        if not user.mfa_secret:
            return error_response('MFA not enrolled. Call /auth/mfa/enroll first', 400)

        secret = decrypt_data(user.mfa_secret)
        if not secret:
            record_mfa_unavailable(user.id, 'secret_decryption_empty')
            return error_response(MFA_UNAVAILABLE_MESSAGE, 503)

        totp = pyotp.TOTP(secret)
        if not totp.verify(totp_code):
            return error_response('Invalid TOTP code', 401)

        supabase.table('profiles').update({'mfa_enabled': True}).eq('id', str(user_id)).execute()

        return success_response(message='MFA enabled successfully')
    except (CryptoConfigurationError, CryptoDecryptionError):
        record_mfa_unavailable(user_id, 'secret_decryption_failed')
        return error_response(MFA_UNAVAILABLE_MESSAGE, 503)
    except Exception as e:
        logger.error(f"MFA verify failed: {e}")
        return error_response('MFA verification failed. Please try again.', 500)


@api_bp.route('/auth/mfa/verify-login', methods=['POST'])
@limiter.limit("10/minute")
@jwt_required()
@validate_json(MFASchema)
def mfa_verify_login():
    """Verify TOTP code for login (2nd factor)."""
    claims = get_jwt()
    identity = get_jwt_identity()

    if claims.get('purpose') != MFA_LOGIN_PURPOSE:
        return error_response('Invalid token type for this endpoint', 403)

    user_id = str(identity)
    user = get_user_by_id(user_id)
    if not user:
        return error_response('User not found', 404)

    data = request.validated_data
    totp_code = data.totp_code

    if not user.mfa_secret:
        record_mfa_unavailable(user.id, 'secret_missing')
        return error_response(MFA_UNAVAILABLE_MESSAGE, 503)

    try:
        secret = decrypt_data(user.mfa_secret)
    except (CryptoConfigurationError, CryptoDecryptionError):
        record_mfa_unavailable(user.id, 'secret_decryption_failed')
        return error_response(MFA_UNAVAILABLE_MESSAGE, 503)
    if not secret:
        record_mfa_unavailable(user.id, 'secret_decryption_empty')
        return error_response(MFA_UNAVAILABLE_MESSAGE, 503)

    totp = pyotp.TOTP(secret)
    if not totp.verify(totp_code):
        valid_recovery = False
        if user.recovery_codes and len(totp_code) > 6:
            updated_codes = []
            try:
                for enc_code in user.recovery_codes:
                    dec_code = decrypt_data(enc_code)
                    if not dec_code:
                        raise CryptoDecryptionError('Recovery code decrypted to an empty value')
                    if not valid_recovery and hmac.compare_digest(dec_code, totp_code):
                        valid_recovery = True
                    else:
                        updated_codes.append(enc_code)
            except (CryptoConfigurationError, CryptoDecryptionError):
                record_mfa_unavailable(user.id, 'recovery_code_decryption_failed')
                return error_response(MFA_UNAVAILABLE_MESSAGE, 503)

            if valid_recovery:
                supabase.table('profiles').update(
                    {'recovery_codes': updated_codes}
                ).eq('id', str(user.id)).execute()

        if not valid_recovery:
            return error_response('Invalid TOTP or recovery code', 401)

    # Convert temp session to full session
    access_token = create_access_token(identity=str(user.id))
    refresh_token = create_refresh_token(identity=str(user.id))

    # Log login success
    try:
        supabase.table('activity_logs').insert({
            'user_id': str(user.id),
            'action': 'login_mfa',
            'ip_address': request.remote_addr
        }).execute()
    except Exception:
        pass

    return success_response({
        'user': {
            'id': user.id,
            'email': user.email,
            'display_name': user.display_name,
            'role': user.role,
            'avatar_url': user.avatar_url,
            'mfa_enabled': user.mfa_enabled,
        },
        'access_token': access_token,
        'refresh_token': refresh_token,
    })


@api_bp.route('/auth/google', methods=['POST'])
@limiter.limit("10/minute")
@validate_json(GoogleAuthSchema)
def google_auth():
    """Exchange Supabase Auth token for Backend JWT."""
    data = request.validated_data

    supabase_token = data.access_token

    try:
        # Verify token with Supabase
        user_response = supabase.auth.get_user(supabase_token)
        if not user_response.user:
            return error_response('Invalid Supabase token', 401)

        auth_user = user_response.user
        user_id = auth_user.id
        email = auth_user.email

        # Check/Create Profile
        user = get_user_by_id(user_id)
        if not user:
            # First time login with Google -> Create Profile
            display_name = auth_user.user_metadata.get('full_name') or email.split('@')[0]
            avatar_url = auth_user.user_metadata.get('avatar_url') or auth_user.user_metadata.get('picture')

            profile_data = {
                'id': user_id,
                'email': email,
                'display_name': display_name,
                'role': 'analyst',
                'avatar_url': avatar_url,
                'mfa_enabled': False  # Google controls MFA mostly, but we can enable ours too
            }
            try:
                supabase.table('profiles').insert(profile_data).execute()
                user = UserModel.from_dict(profile_data)
            except Exception as e:
                logger.error("Profile creation failed: %s", e)
                # Try fetch again just in case race condition
                user = get_user_by_id(user_id)
                if not user:
                    return error_response('Failed to create user profile', 500)

        # Check MFA
        if user.mfa_enabled:
            temp_token = create_mfa_login_token(user.id)
            return success_response({
                'mfa_required': True,
                'temp_token': temp_token
            }, message='MFA verification required')

        # Generate Backend Tokens
        access_token = create_access_token(identity=str(user.id))
        refresh_token = create_refresh_token(identity=str(user.id))

        # Session & Activity Log
        try:
            # Basic session tracking
            supabase.table('activity_logs').insert({
                'user_id': str(user.id),
                'action': 'login_google',
                'ip_address': request.remote_addr
            }).execute()
        except Exception:
            pass

        return success_response({
            'user': {
                'id': user.id,
                'email': user.email,
                'display_name': user.display_name,
                'role': user.role,
                'avatar_url': user.avatar_url,
                'mfa_enabled': user.mfa_enabled,
            },
            'access_token': access_token,
            'refresh_token': refresh_token,
        })

    except Exception as e:
        logger.error("Google Auth Error: %s", e)
        return error_response('Authentication failed', 401)


def backend_readiness():
    """Return dependency readiness without exposing provider details."""
    components = {
        'configuration': 'ready',
        'database': 'ready',
        'ml_service': 'ready',
    }

    if os.getenv('FLASK_CONFIG') == 'production':
        from validate_env import validate

        if validate():
            components['configuration'] = 'not_ready'

    supabase_url = os.getenv('SUPABASE_URL', '').rstrip('/')
    supabase_key = os.getenv('SUPABASE_SERVICE_KEY') or os.getenv('SUPABASE_KEY', '')
    try:
        if not supabase_url or not supabase_key:
            raise RuntimeError('Supabase readiness configuration is unavailable')
        response = requests.get(
            f'{supabase_url}/rest/v1/profiles',
            params={'select': 'id', 'limit': '0'},
            headers={
                'apikey': supabase_key,
                'Authorization': f'Bearer {supabase_key}',
            },
            timeout=(1, 2),
        )
        response.raise_for_status()
    except Exception:
        components['database'] = 'not_ready'

    try:
        from ..services.ml_client import MLClient

        if not MLClient().health_check():
            components['ml_service'] = 'not_ready'
    except Exception:
        components['ml_service'] = 'not_ready'

    ready = all(value == 'ready' for value in components.values())
    return {
        'status': 'ready' if ready else 'not_ready',
        'service': 'backend-api',
        'components': components,
    }, 200 if ready else 503


@api_bp.route('/health/live', methods=['GET'])
def health_live():
    """Process liveness endpoint with no external dependency checks."""
    return jsonify({
        'status': 'alive',
        'service': 'backend-api',
    }), 200


@api_bp.route('/health/ready', methods=['GET'])
def health_ready():
    """Dependency readiness endpoint."""
    payload, status_code = backend_readiness()
    return jsonify(payload), status_code


@api_bp.route('/health', methods=['GET'])
def health_check():
    """Liveness alias for uptime pings and the frontend proxy check.

    Readiness (database + ML) lives at /api/health/ready; keeping this cheap
    means a sleeping ML Space or a cold database cannot fail a deploy gate
    that only asks whether the API process is reachable.
    """
    return health_live()
