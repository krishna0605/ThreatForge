"""Finished scans, seen as reports."""
import logging

from flask import jsonify, request
from flask_jwt_extended import jwt_required

from . import api_bp
from ..services.report_research_evidence import assemble_research_evidence
from ..services.scan_results import detail, load_files, load_findings, load_scan
from ..services.scan_search import delete_scans, pagination, search
from ..services.verdict import VERDICTS
from ..utils.auth import get_current_user_id
from ..utils.paging import page_arguments

logger = logging.getLogger('threatforge.reports')

SHOW = ('to_review', 'reviewed', *VERDICTS)
MOST_AT_ONCE = 100


@api_bp.route('/reports', methods=['GET'])
@jwt_required()
def list_reports():
    """List finished scans. Takes the same options as the list of scans."""
    page, per_page = page_arguments()
    show = request.args.get('show')
    try:
        reports, total = search(
            get_current_user_id(),
            text=request.args.get('q', ''),
            show=show if show in SHOW else 'finished',
            days=request.args.get('days', type=int),
            sort=request.args.get('sort', 'newest'),
            page=page, per_page=per_page,
        )
        return jsonify({'reports': reports, 'pagination': pagination(page, per_page, total)}), 200
    except Exception:
        logger.exception("Failed to list reports")
        return jsonify({'error': 'Internal server error'}), 500


@api_bp.route('/reports/<report_id>', methods=['GET'])
@jwt_required()
def get_report(report_id):
    """Get report detail."""
    user_id = get_current_user_id()
    try:
        scan = load_scan(report_id, user_id)
        if not scan:
            return jsonify({'error': 'Report not found'}), 404
        report = detail(scan, load_files(report_id), load_findings(report_id))
        report['research_evidence'] = assemble_research_evidence(
            report_id, report['findings'], report['files'], report['score'])
        return jsonify(report), 200
    except Exception:
        logger.exception("Failed to get a report")
        return jsonify({'error': 'Internal server error'}), 500


@api_bp.route('/reports/batch-delete', methods=['POST'])
@jwt_required()
def batch_delete_reports():
    """Delete several scans in one request."""
    ids = (request.get_json(silent=True) or {}).get('ids')
    if not isinstance(ids, list) or not ids:
        return jsonify({'error': 'No report ids provided'}), 400
    if len(ids) > MOST_AT_ONCE:
        return jsonify({'error': f'Delete at most {MOST_AT_ONCE} reports at once'}), 400
    try:
        return jsonify({'deleted': delete_scans(get_current_user_id(), ids)}), 200
    except Exception:
        logger.exception("Failed to delete reports")
        return jsonify({'error': 'Internal server error'}), 500
