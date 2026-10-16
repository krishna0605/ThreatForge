"""Links that let someone without an account read one scan report."""
import logging
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from ..services.report_research_evidence import assemble_research_evidence
from ..services.scan_results import detail, load_files, load_findings, load_scan, now
from ..supabase_client import supabase
from ..utils.auth import get_current_user_id
from ..utils.links import frontend_url

logger = logging.getLogger('threatforge.shared')

shared_bp = Blueprint('shared', __name__)

LINK_DAYS = 7


def frontend_url() -> str:
    """Where people open the app. The request itself comes through the app's own server."""
    allowed = [origin.strip() for origin in current_app.config.get('CORS_ORIGINS') or []]
    address = (
        current_app.config.get('FRONTEND_URL')
        or next((origin for origin in allowed if origin and origin != '*'), None)
        or request.headers.get('Origin')
        or 'http://localhost:3000'
    )
    return address.rstrip('/')


def _present(link: dict) -> dict:
    return {
        'id': link['id'],
        'token': link['share_token'],
        'share_url': f"{frontend_url()}/report/{link['share_token']}",
        'created_at': link.get('created_at'),
        'expires_at': link['expires_at'],
    }


def _open_links(scan_id: str) -> list[dict]:
    """The links of a scan that still work, newest first."""
    return supabase.table('shared_reports').select('id, share_token, created_at, expires_at') \
        .eq('scan_id', scan_id).eq('is_active', True).gt('expires_at', now()) \
        .order('created_at', desc=True).execute().data or []


@shared_bp.route('/scans/<scan_id>/share', methods=['GET'])
@jwt_required()
def list_share_links(scan_id):
    """List the links to a scan that still work."""
    if not load_scan(scan_id, get_current_user_id()):
        return jsonify({'error': 'Scan not found'}), 404
    return jsonify({'links': [_present(link) for link in _open_links(scan_id)]}), 200


@shared_bp.route('/scans/<scan_id>/share', methods=['POST'])
@jwt_required()
def create_share_link(scan_id):
    """Create a link to a finished scan, or return the one that already works."""
    user_id = get_current_user_id()
    scan = load_scan(scan_id, user_id)
    if not scan:
        return jsonify({'error': 'Scan not found'}), 404
    if scan.get('status') != 'completed':
        return jsonify({'error': 'Only a finished scan can be shared'}), 409

    existing = _open_links(scan_id)
    if existing:
        return jsonify({**_present(existing[0]), 'reused': True}), 200

    link = {
        'id': str(uuid.uuid4()),
        'scan_id': scan_id,
        'user_id': user_id,
        'share_token': secrets.token_urlsafe(32),
        'created_at': now(),
        'expires_at': (datetime.now(timezone.utc) + timedelta(days=LINK_DAYS)).isoformat(),
        'is_active': True,
    }
    supabase.table('shared_reports').insert(link).execute()
    return jsonify(_present(link)), 201


@shared_bp.route('/scans/<scan_id>/share/<uuid:link_id>', methods=['DELETE'])
@jwt_required()
def revoke_share_link(scan_id, link_id):
    """Switch a link off. Whoever has it can no longer open the report."""
    if not load_scan(scan_id, get_current_user_id()):
        return jsonify({'error': 'Scan not found'}), 404
    revoked = supabase.table('shared_reports').update({'is_active': False}) \
        .eq('id', str(link_id)).eq('scan_id', scan_id).eq('is_active', True).execute()
    if not revoked.data:
        return jsonify({'error': 'This link does not exist or is already switched off'}), 404
    return jsonify({'message': 'The link no longer works'}), 200


@shared_bp.route('/shared/<token>', methods=['GET'])
def get_shared_report(token):
    """Read a report through its link. No account needed."""
    links = supabase.table('shared_reports').select('*') \
        .eq('share_token', token).eq('is_active', True).limit(1).execute().data
    if not links:
        return jsonify({'error': 'Report not found or link has expired'}), 404
    link = links[0]

    expires_at = datetime.fromisoformat(link['expires_at'].replace('Z', '+00:00'))
    if datetime.now(timezone.utc) > expires_at:
        supabase.table('shared_reports').update({'is_active': False}).eq('id', link['id']).execute()
        return jsonify({'error': 'This share link has expired'}), 410

    scan_id = link['scan_id']
    scan = load_scan(scan_id)
    if not scan:
        return jsonify({'error': 'Scan not found'}), 404

    report = detail(scan, load_files(scan_id), load_findings(scan_id), shared=True)
    return jsonify({
        **report,
        'research_evidence': assemble_research_evidence(
            scan_id, report['findings'], report['files'], report['score']),
        'shared_at': link['created_at'],
        'expires_at': link['expires_at'],
    }), 200
