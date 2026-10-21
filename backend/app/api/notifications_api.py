"""Notifications: what happened, and how someone wants to hear about it."""
import logging
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..extensions import limiter
from ..schemas.notifications import PushSubscriptionSchema, UpdateNotificationPrefsSchema
from ..services.notifications import DEFAULTS, email_ready, preferences, push_key, send_test_notification
from ..supabase_client import supabase
from ..utils.auth import get_current_user_id
from ..utils.validation import validate_json

logger = logging.getLogger('threatforge.notifications_api')

notifications_bp = Blueprint('notifications', __name__)


def _change(user_id: str, **changes):
    supabase.table('notification_preferences').upsert({
        **preferences(user_id), **changes,
        'user_id': user_id, 'updated_at': datetime.now(timezone.utc).isoformat(),
    }).execute()


def _shown(user_id: str) -> dict:
    """The choices, and which channels this server can use at all."""
    chosen = preferences(user_id)
    return {
        **{name: chosen[name] for name in DEFAULTS},
        'email_ready': email_ready(),
        'push_key': push_key(),
        'push_on': bool(chosen['push_subscription']),
    }


@notifications_bp.route('/notifications/preferences', methods=['GET'])
@jwt_required()
def get_notification_prefs():
    """Get user's notification preferences."""
    user_id = get_current_user_id()
    try:
        res = supabase.table('notification_preferences') \
            .select('*').eq('user_id', user_id).limit(1).execute()
        if res.data:
            prefs = res.data[0]
            # Don't expose push subscription details to frontend
            prefs.pop('push_subscription', None)
            return jsonify(prefs), 200
        # Return defaults
        return jsonify({
            'user_id': user_id,
            'email_threat_alerts': True,
            'email_scan_completions': True,
            'email_weekly_digest': False,
            'push_critical_alerts': True,
            'push_scan_updates': False,
        }), 200
    except Exception as e:
        logger.error("Failed to get preferences: %s", e)
        return jsonify({'error': 'Internal server error'}), 500


@notifications_bp.route('/notifications/preferences', methods=['PUT'])
@jwt_required()
@validate_json(UpdateNotificationPrefsSchema)
def update_notification_prefs():
    """Update notification preferences."""
    user_id = get_current_user_id()
    data = request.validated_data

    # Pydantic dump excluding None to only update sent fields
    update = data.model_dump(exclude_unset=True)
    update['updated_at'] = datetime.now(timezone.utc).isoformat()

    try:
        # Check if row exists
        existing = supabase.table('notification_preferences') \
            .select('user_id').eq('user_id', user_id).limit(1).execute()

        if existing.data:
            supabase.table('notification_preferences') \
                .update(update).eq('user_id', user_id).execute()
        else:
            update['user_id'] = user_id
            supabase.table('notification_preferences').insert(update).execute()

        return jsonify({'message': 'Preferences updated'}), 200
    except Exception as e:
        logger.error("Failed to update preferences: %s", e)
        return jsonify({'error': 'Internal server error'}), 500

# ── Notification History ─────────────────────────


@notifications_bp.route('/notifications', methods=['GET'])
@jwt_required()
def get_notifications():
    """Get notification history (paginated)."""
    user_id = get_current_user_id()
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    offset = (page - 1) * per_page

    try:
        res = supabase.table('notifications') \
            .select('*', count='exact') \
            .eq('user_id', user_id) \
            .order('created_at', desc=True) \
            .range(offset, offset + per_page - 1) \
            .execute()

        return jsonify({
            'notifications': res.data or [],
            'total': res.count or 0,
            'page': page,
            'per_page': per_page,
        }), 200
    except Exception as e:
        logger.error("Failed to get notifications: %s", e)
        return jsonify({'error': 'Internal server error'}), 500


@notifications_bp.route('/notifications/unread-count', methods=['GET'])
@jwt_required()
def unread_count():
    """Get unread notification count."""
    user_id = get_current_user_id()
    try:
        res = supabase.table('notifications') \
            .select('id', count='exact') \
            .eq('user_id', user_id) \
            .eq('is_read', False) \
            .execute()
        return jsonify({'count': res.count or 0}), 200
    except Exception as e:
        logger.error("Failed to get unread count: %s", e)
        return jsonify({'error': 'Internal server error'}), 500


@notifications_bp.route('/notifications/<notification_id>/read', methods=['PUT'])
@jwt_required()
def mark_read(notification_id):
    """Mark a single notification as read."""
    user_id = get_current_user_id()
    try:
        supabase.table('notifications') \
            .update({'is_read': True}) \
            .eq('id', notification_id) \
            .eq('user_id', user_id) \
            .execute()
        return jsonify({'message': 'Marked as read'}), 200
    except Exception as e:
        logger.error("Failed to mark notification read: %s", e)
        return jsonify({'error': 'Internal server error'}), 500


@notifications_bp.route('/notifications/read-all', methods=['PUT'])
@jwt_required()
def mark_all_read():
    """Mark all notifications as read."""
    user_id = get_current_user_id()
    try:
        supabase.table('notifications') \
            .update({'is_read': True}) \
            .eq('user_id', user_id) \
            .eq('is_read', False) \
            .execute()
        return jsonify({'message': 'All marked as read'}), 200
    except Exception as e:
        logger.error("Failed to mark all read: %s", e)
        return jsonify({'error': 'Internal server error'}), 500

# ── Push Subscription ────────────────────────────


@notifications_bp.route('/notifications/push/subscribe', methods=['POST'])
@jwt_required()
@validate_json(PushSubscriptionSchema)
def push_subscribe():
    """Store the browser's push subscription object."""
    user_id = get_current_user_id()
    data = request.validated_data
    subscription = data.subscription

    try:
        existing = supabase.table('notification_preferences') \
            .select('user_id').eq('user_id', user_id).limit(1).execute()

        if existing.data:
            supabase.table('notification_preferences') \
                .update({'push_subscription': subscription,
                         'updated_at': datetime.now(timezone.utc).isoformat()}) \
                .eq('user_id', user_id).execute()
        else:
            supabase.table('notification_preferences').insert({
                'user_id': user_id,
                'push_subscription': subscription,
            }).execute()

        return jsonify({'message': 'Push subscription saved'}), 200
    except Exception as e:
        logger.error("Failed to subscribe push: %s", e)
        return jsonify({'error': 'Internal server error'}), 500


@notifications_bp.route('/notifications/push/unsubscribe', methods=['POST'])
@jwt_required()
def push_unsubscribe():
    """Remove push subscription."""
    user_id = get_current_user_id()
    try:
        supabase.table('notification_preferences') \
            .update({'push_subscription': None,
                     'updated_at': datetime.now(timezone.utc).isoformat()}) \
            .eq('user_id', user_id).execute()
        return jsonify({'message': 'Push subscription removed'}), 200
    except Exception as e:
        logger.error("Failed to unsubscribe push: %s", e)
        return jsonify({'error': 'Internal server error'}), 500

# ── Test & Weekly Digest ─────────────────────────


@notifications_bp.route('/notifications/test', methods=['POST'])
@jwt_required()
@validate_json(TestNotificationSchema)
def test_notification():
    """Send a test notification to verify setup."""
    user_id = get_current_user_id()
    data = request.validated_data
    channel = data.channel
    results = send_test_notification(user_id, channel)
    return jsonify({'message': 'Test sent', 'results': results}), 200


@notifications_bp.route('/notifications/weekly-digest', methods=['POST'])
@jwt_required()
def trigger_weekly_digest():
    """Manually trigger weekly digest (for testing)."""
    user_id = get_current_user_id()
    send_weekly_digest(user_id)
    return jsonify({'message': 'Weekly digest sent'}), 200
