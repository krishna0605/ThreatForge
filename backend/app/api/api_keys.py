"""API Key Management Endpoints"""
from flask import request
from flask_jwt_extended import jwt_required
import secrets
import hashlib
from datetime import datetime, timezone
import uuid
import logging

from . import api_bp
from ..utils.responses import success_response, error_response
from ..supabase_client import supabase
from ..utils.auth import get_current_user_id

logger = logging.getLogger('threatforge.api_keys')


def hash_key(key: str) -> str:
    """SHA-256 hash of the API key."""
    return hashlib.sha256(key.encode()).hexdigest()


@api_bp.route('/api-keys', methods=['POST'])
@jwt_required()
def create_api_key():
    """Generate a new API key."""
    user_id = get_current_user_id()
    data = request.get_json() or {}
    label = data.get('label', 'Default Key')

    # Generate secure key: tf_sk_<random_hex>
    raw_key = f"tf_sk_{secrets.token_hex(24)}"
    key_hash = hash_key(raw_key)

    try:
        # Check limit (e.g., max 5 keys per user)
        count_res = supabase.table('api_keys').select('id', count='exact', head=True)\
            .eq('user_id', user_id).execute()
        if count_res.count and count_res.count >= 5:
            return error_response('API key limit reached (max 5)', 400)

        new_key = {
            'id': str(uuid.uuid4()),
            'user_id': user_id,
            'key_hash': key_hash,
            'label': label,
            'is_active': True,
            'created_at': datetime.now(timezone.utc).isoformat(),
            'last_used_at': None
        }

        supabase.table('api_keys').insert(new_key).execute()

        # Log action
        supabase.table('activity_logs').insert({
            'user_id': user_id,
            'action': 'api_key_created',
            'resource_type': 'api_key',
            'metadata': {'label': label},
            'ip_address': request.remote_addr
        }).execute()

        return success_response({
            'api_key': raw_key,
            'label': label,
            'note': 'Store this key securely. It will not be shown again.'
        }, message='API key created', status_code=201)

    except Exception as e:
        logger.error("Failed to create API key: %s", e)
        return error_response('Internal server error', 500)


@api_bp.route('/api-keys', methods=['GET'])
@jwt_required()
def list_api_keys():
    """List the person's API keys, without their secrets."""
    return jsonify({'keys': api_keys.list_keys(get_current_user_id()), 'most': api_keys.MOST_KEYS}), 200


@api_bp.route('/api-keys', methods=['POST'])
@jwt_required()
@validate_json(CreateApiKeySchema)
def create_api_key():
    """Create an API key. This answer is the only place its secret is ever shown."""
    user_id = get_current_user_id()
    wanted = request.validated_data
    if len(api_keys.list_keys(user_id)) >= api_keys.MOST_KEYS:
        return jsonify({'error': f'You can have {api_keys.MOST_KEYS} keys. Delete one you no longer use.'}), 400

    key = api_keys.create_key(user_id, wanted.label, wanted.expires_in_days)
    activity.record(user_id, 'api_key_created', 'api_key', key['id'], {'label': key['label']})
    return jsonify({'key': key}), 201


@api_bp.route('/api-keys/<uuid:key_id>', methods=['DELETE'])
@jwt_required()
def delete_api_key(key_id):
    """Delete an API key. Programs that use it are refused from then on."""
    user_id = get_current_user_id()
    gone = api_keys.delete_key(user_id, str(key_id))
    if not gone:
        return jsonify({'error': 'This key does not exist any more.'}), 404
    activity.record(user_id, 'api_key_deleted', 'api_key', str(key_id), {'label': gone.get('label')})
    return jsonify({'message': 'Key deleted'}), 200
