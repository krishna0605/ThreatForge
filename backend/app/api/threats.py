"""Known attacks from a public catalog, and what was found in the person's own files."""
from flask import jsonify, request
from flask_jwt_extended import jwt_required

from . import api_bp
from ..services import known_attacks, places
from ..utils.auth import get_current_user_id
from ..utils.paging import page_arguments


@api_bp.route('/threats/attacks', methods=['GET'])
@jwt_required()
def list_known_attacks():
    """Software flaws that attackers use right now, searchable by product or CVE number."""
    page, per_page = page_arguments(20)
    found = known_attacks.find(
        request.args.get('q', '')[:100], request.args.get('ransomware') == 'true', page, per_page)
    if found is None:
        return jsonify({'error': 'The public catalog cannot be reached right now. Please try again later.'}), 503
    return jsonify(found), 200


@api_bp.route('/threats/findings', methods=['GET'])
@jwt_required()
def list_recent_findings():
    """The latest serious findings in the person's files."""
    return jsonify({'findings': places.recent_findings(get_current_user_id())}), 200


@api_bp.route('/threats/places', methods=['GET'])
@jwt_required()
def list_places():
    """The countries that the addresses in the person's files belong to."""
    return jsonify(places.places(get_current_user_id())), 200
