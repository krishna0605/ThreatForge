"""The numbers on the dashboard."""
import logging

from flask import jsonify, request
from flask_jwt_extended import jwt_required

from . import api_bp
from ..services.scan_search import overview
from ..utils.auth import get_current_user_id

logger = logging.getLogger('threatforge.dashboard')

FURTHEST_OFFSET = 14 * 60


@api_bp.route('/dashboard/overview', methods=['GET'])
@jwt_required()
def get_dashboard_overview():
    """Counts, the last seven days and what was found, all from the person's own scans.

    `offset` is how many minutes the reader's clock is ahead of UTC.
    """
    offset = request.args.get('offset', 0, type=int)
    try:
        limited = max(-FURTHEST_OFFSET, min(offset, FURTHEST_OFFSET))
        return jsonify(overview(get_current_user_id(), limited)), 200
    except Exception:
        logger.exception("Failed to count for the dashboard")
        return jsonify({'error': 'Internal server error'}), 500
