"""API Key Management Endpoints"""
from flask import jsonify, request
from flask_jwt_extended import jwt_required

from . import api_bp
from ..schemas.api_keys import CreateApiKeySchema
from ..services import activity, api_keys
from ..utils.auth import get_current_user_id
from ..utils.validation import validate_json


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
