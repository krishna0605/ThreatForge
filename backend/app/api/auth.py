"""Auth Endpoints — Supabase Implementation"""
import os

from flask import g, jsonify, request
from flask_jwt_extended import (
    create_access_token, create_refresh_token,
    jwt_required, get_jwt_identity, get_jwt, verify_jwt_in_request,
)
import requests
import uuid
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from . import api_bp
from ..extensions import limiter
from ..supabase_client import supabase, user_auth
from ..models.user import UserModel
from .security import parse_user_agent
from ..services import accounts, activity, second_step, sessions
from ..services.auth_service import revoke_token, token_session
from ..utils.responses import success_response, error_response
from ..utils.auth import get_current_user_id
from ..utils.crypto import CryptoError
from ..utils.links import frontend_url
from ..utils.validation import validate_json
from ..schemas.auth import (
    ForgotPasswordSchema, GoogleAuthSchema, LoginSchema, MFASchema, ProfileSchema, ResetPasswordSchema, SignupSchema,
)

logger = logging.getLogger('threatforge.auth')
MFA_LOGIN_PURPOSE = 'mfa_login'
MFA_LOGIN_TOKEN_TTL = timedelta(minutes=5)
MFA_UNAVAILABLE_MESSAGE = (
    'MFA verification is temporarily unavailable. Retry shortly or contact support.'
)
SIGN_IN_UNAVAILABLE_MESSAGE = 'Sign-in is temporarily unavailable. Please try again shortly.'
# Six digits can be guessed when someone may try often enough, from many addresses.
CODES_PER_ACCOUNT = '20/hour'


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

        # The database already made a profile for the new account.
        supabase.table('profiles').update({
            'display_name': display_name or email.split('@')[0],
            'role': 'analyst',
        }).eq('id', user_id).execute()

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


def finish_sign_in(account: accounts.Account, action: str, ask_for_code: bool = False):
    """Answer a sign-in: with a session, with the wish for a code, or with a refusal."""
    user_id = str(account.user.id)
    if not account.allows(request.remote_addr):
        activity.record(user_id, 'login_refused', details={'reason': 'allowlist'})
        return error_response('This account does not allow sign-ins from your address.', 403)
    if ask_for_code:
        # Only good for sending the code, and only for a few minutes.
        return success_response(
            {'mfa_required': True, 'temp_token': create_mfa_login_token(user_id)}, message='MFA verification required')
    return success_response(start_session(account.user, action))


def confirmed(proof, **guess: str) -> accounts.Account | None:
    """The account whose id `proof` returns.

    Its data is asked for at the same time, by what the request says about itself. It only
    counts when it belongs to the person who was confirmed.
    """
    with ThreadPoolExecutor(max_workers=1) as beside:
        early = beside.submit(accounts.find, **guess)
        user_id = proof()
        account = early.result()
    return account if account and str(account.user.id) == user_id else accounts.find(id=user_id)


@api_bp.route('/auth/login', methods=['POST'])
@limiter.limit("10/minute")
@validate_json(LoginSchema)
def login():
    """Sign in with email and password."""
    email, password = request.validated_data.email.lower(), request.validated_data.password
    try:
        account = confirmed(lambda: accounts.check_password(email, password), email=email)
    except accounts.Refused as error:
        if error.status == 429:
            return error_response('Too many attempts. Please wait a minute.', 429)
        return error_response('Invalid email or password', 401)
    except Exception as error:
        logger.error("Sign-in failed: %s", error)
        return error_response(SIGN_IN_UNAVAILABLE_MESSAGE, 503)
    if not account:
        return error_response('User profile not found', 404)
    return finish_sign_in(account, 'login', ask_for_code=account.asks_for_code())


@api_bp.route('/auth/me', methods=['GET'])
@jwt_required()
def get_me():
    """Get current user profile."""
    user_id = get_current_user_id()
    user = get_user_by_id(user_id)

    if not user:
        return error_response('User not found', 404)

    return success_response(public_profile(user))


@api_bp.route('/auth/me', methods=['PUT'])
@jwt_required()
@validate_json(ProfileSchema)
def update_me():
    """Change the name shown in the app."""
    user_id = get_current_user_id()
    try:
        changed = supabase.table('profiles').update({
            'display_name': request.validated_data.display_name,
        }).eq('id', user_id).execute()
    except Exception:
        logger.exception("Could not change the profile")
        return error_response('Your name could not be saved. Please try again.', 500)
    if not changed.data:
        return error_response('User not found', 404)
    return success_response(public_profile(UserModel.from_dict(changed.data[0])), message='Name saved')


def public_profile(user: UserModel) -> dict:
    return {
        'id': user.id,
        'email': user.email,
        'display_name': user.display_name,
        'role': user.role,
        'avatar_url': user.avatar_url,
        'mfa_enabled': user.mfa_enabled,
        'recovery_codes_left': len(user.recovery_codes or []) if user.mfa_enabled else 0,
        'created_at': user.created_at,
    }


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

    # End the whole session, so its refresh token stops working too.
    session = token_session(get_jwt())
    if session:
        revoke_token(session)
        supabase.table('user_sessions').update({'is_revoked': True}).eq('token_jti', session).execute()

    return success_response(message='Logged out successfully')


@api_bp.route('/auth/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh():
    """Issue the next access token and note that this device is still in use."""
    session = token_session(get_jwt())
    try:
        supabase.table('user_sessions').update({
            'last_active_at': datetime.now(timezone.utc).isoformat(),
        }).eq('token_jti', session).execute()
    except Exception:
        logger.exception("Could not note that a session is in use")
    access_token = create_access_token(identity=get_jwt_identity(), additional_claims={'sid': session})
    return success_response({'access_token': access_token})


@api_bp.route('/auth/forgot-password', methods=['POST'])
@limiter.limit("3/minute")
@validate_json(ForgotPasswordSchema)
def forgot_password():
    """Send an email with a link to choose a new password."""
    try:
        supabase.auth.reset_password_for_email(
            request.validated_data.email.lower(), {'redirect_to': f'{frontend_url()}/reset-password'})
    except Exception as error:
        logger.error("Reset password error: %s", error)
        if getattr(error, 'status', None) == 429:
            return error_response('Too many emails were asked for. Please try again later.', 429)
        return error_response('Failed to send reset email. Please try again or contact support.', 500)
    return success_response(message='If an account exists, a password reset email has been sent')


@api_bp.route('/auth/reset-password', methods=['POST'])
@limiter.limit("5/minute")
@validate_json(ResetPasswordSchema)
def reset_password():
    """Save a new password with the token from the emailed link, and sign out every device."""
    wanted = request.validated_data
    try:
        user_id = accounts.set_password(wanted.access_token, wanted.password)
    except accounts.Refused as error:
        if error.status in (401, 403):
            return error_response('This link has expired. Ask for a new one.', 401)
        return error_response(str(error) or 'This password cannot be used. Choose another one.', 400)
    except Exception as error:
        logger.error("A new password was not saved: %s", error)
        return error_response('The password could not be saved. Please try again shortly.', 503)
    try:
        # Whoever knew the old password may still be signed in somewhere.
        ended = sessions.end_all(user_id)
        activity.record(user_id, 'password_reset', details={'signed_out': ended})
    except Exception:
        logger.exception("Could not end the sessions after a password reset")
        return error_response(
            'Your new password is saved, but other devices may still be signed in. Check them in the settings.', 500)
    return success_response(message='Password saved')


@api_bp.route('/auth/mfa/enroll', methods=['POST'])
@jwt_required()
@limiter.limit("10/minute")
def mfa_enroll():
    """Make a secret for an authenticator app. It has no effect until a code confirms it."""
    user = get_user_by_id(get_current_user_id())
    if not user:
        return error_response('User not found', 404)
    if user.mfa_enabled:
        # A new secret here would lock the person out of their account.
        return error_response('The second step is already on. Turn it off first to set up another app.', 409)
    try:
        created = second_step.create(user.email)
    except CryptoError:
        logger.exception("Could not encrypt a new second step")
        return error_response('This cannot be set up right now. Please try again later.', 503)
    supabase.table('profiles').update(created['stored']).eq('id', str(user.id)).execute()
    return success_response(created['shown'])


@api_bp.route('/auth/mfa/verify', methods=['POST'])
@jwt_required()
@limiter.limit("10/minute")
@validate_json(MFASchema)
def mfa_verify():
    """Turn the second step on, once a code shows that the app is set up correctly."""
    user = get_user_by_id(get_current_user_id())
    if not user:
        return error_response('User not found', 404)
    if not user.mfa_secret:
        return error_response('Start the setup again to get a new code to scan.', 400)
    try:
        correct, _ = second_step.accepts(request.validated_data.totp_code, user.mfa_secret)
    except CryptoError as error:
        record_mfa_unavailable(user.id, type(error).__name__)
        return error_response(MFA_UNAVAILABLE_MESSAGE, 503)
    if not correct:
        return error_response('This code is not correct. Wait for the next one and try again.', 400)

    supabase.table('profiles').update({'mfa_enabled': True}).eq('id', str(user.id)).execute()
    activity.record(str(user.id), 'mfa_enabled')
    return success_response(message='Second step turned on')


def account_of_code() -> str:
    """Counts the codes tried for one account, wherever they come from."""
    try:
        verify_jwt_in_request()
        return f'code:{get_jwt_identity()}'
    except Exception:
        return f'code:{request.remote_addr}'  # refused anyway


@api_bp.route('/auth/mfa/verify-login', methods=['POST'])
@limiter.limit("10/minute")
@limiter.limit(CODES_PER_ACCOUNT, key_func=account_of_code)
@jwt_required()
@validate_json(MFASchema)
def mfa_verify_login():
    """Finish a sign-in with a code from the app, or with a recovery code."""
    if get_jwt().get('purpose') != MFA_LOGIN_PURPOSE:
        return error_response('Invalid token type for this endpoint', 403)

    try:
        account = accounts.find(id=str(get_jwt_identity()))
    except Exception as error:
        logger.error("Could not read an account: %s", error)
        return error_response(SIGN_IN_UNAVAILABLE_MESSAGE, 503)
    if not account:
        return error_response('User not found', 404)
    user = account.user
    try:
        correct, codes_left = second_step.accepts(
            request.validated_data.totp_code, user.mfa_secret, user.recovery_codes)
    except CryptoError as error:
        record_mfa_unavailable(user.id, type(error).__name__)
        return error_response(MFA_UNAVAILABLE_MESSAGE, 503)
    if not correct:
        return error_response('Invalid code', 401)
    if codes_left is not None:
        supabase.table('profiles').update({'recovery_codes': codes_left}).eq('id', str(user.id)).execute()
    return finish_sign_in(account, 'login_mfa')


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

        return open_session(user, 'login_google')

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
