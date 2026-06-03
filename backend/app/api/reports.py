"""Report endpoints backed by completed scan data."""
import hashlib
import os
from datetime import datetime, timedelta, timezone

from flask import jsonify, request
from flask_jwt_extended import jwt_required

from . import api_bp
from ..supabase_client import supabase
from ..utils.auth import get_current_user_id
from ..services.report_research_evidence import assemble_research_evidence


def _confidence_for_scan(scan: dict) -> float:
    seed = int(hashlib.sha256(scan['id'].encode('utf-8')).hexdigest()[:8], 16)
    jitter = (seed % 50) / 10
    confidence = 100 - (scan.get('threats_found') or 0) * 12 + jitter
    return round(max(60, min(99.9, confidence)), 1)


def _format_report(scan: dict) -> dict:
    files = scan.get('scan_files') or []
    first_file = files[0] if files else {}
    return {
        'id': scan['id'],
        'status': scan.get('status'),
        'filename': first_file.get('filename'),
        'file_size': first_file.get('file_size') or 0,
        'threats_found': scan.get('threats_found') or 0,
        'duration_seconds': scan.get('duration_seconds'),
        'created_at': scan.get('created_at'),
        'completed_at': scan.get('completed_at'),
        'scan_type': scan.get('scan_type'),
        'confidence': _confidence_for_scan(scan),
    }


@api_bp.route('/reports', methods=['GET'])
@jwt_required()
def list_reports():
    """List report summaries with filters and aggregate stats."""
    user_id = get_current_user_id()
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 10, type=int), 50)
    search = (request.args.get('search') or '').strip().lower()
    threat = request.args.get('threat', 'all')
    date_filter = request.args.get('date', 'all')

    try:
        query = supabase.table('scans').select(
            'id,status,scan_type,threats_found,duration_seconds,created_at,completed_at,scan_files(filename,file_size)'
        ).eq('user_id', user_id).eq('status', 'completed').order('created_at', desc=True).limit(1000)

        if date_filter in {'7d', '30d', '90d'}:
            days = int(date_filter[:-1])
            since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
            query = query.gte('created_at', since)

        result = query.execute()
        reports = [_format_report(scan) for scan in (result.data or [])]

        if search:
            reports = [
                report for report in reports
                if search in (report.get('filename') or '').lower() or search in report['id'].lower()
            ]

        if threat != 'all':
            def matches_threat(report):
                threats = report['threats_found']
                if threat == 'critical':
                    return threats >= 3
                if threat == 'high':
                    return threats == 2
                if threat == 'medium':
                    return threats == 1
                if threat == 'clean':
                    return threats == 0
                return True
            reports = [report for report in reports if matches_threat(report)]

        total = len(reports)
        start = (page - 1) * per_page
        end = start + per_page
        page_reports = reports[start:end]
        storage_bytes = sum(report.get('file_size') or 0 for report in reports)

        return jsonify({
            'reports': page_reports,
            'stats': {
                'total': total,
                'critical': sum(1 for report in reports if report['threats_found'] >= 3),
                'storage_bytes': storage_bytes,
                'storage': f'{storage_bytes / (1024 * 1024 * 1024):.1f} GB',
            },
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': total,
                'pages': (total + per_page - 1) // per_page,
            },
        }), 200
    except Exception:
        return jsonify({'error': 'Internal server error'}), 500


@api_bp.route('/reports/<report_id>', methods=['GET'])
@jwt_required()
def get_report(report_id):
    """Get report detail."""
    user_id = get_current_user_id()
    try:
        scan_res = supabase.table('scans').select('*').eq('id', report_id).eq('user_id', user_id).single().execute()
        if not scan_res.data:
            return jsonify({'error': 'Report not found'}), 404

        files_res = supabase.table('scan_files').select('*').eq('scan_id', report_id).execute()
        findings_res = supabase.table('findings').select('*, rule_matches(rule_name, matched_strings)') \
            .eq('scan_id', report_id).execute()

        return jsonify({
            **scan_res.data,
            'files': files_res.data or [],
            'findings': findings_res.data or [],
            'confidence': _confidence_for_scan(scan_res.data),
            'research_evidence': assemble_research_evidence(
                report_id,
                findings_res.data or [],
                files_res.data or [],
            ),
        }), 200
    except Exception:
        return jsonify({'error': 'Internal server error'}), 500


@api_bp.route('/reports/batch-delete', methods=['POST'])
@jwt_required()
def batch_delete_reports():
    """Delete multiple report scans in one request."""
    user_id = get_current_user_id()
    ids = (request.get_json(silent=True) or {}).get('ids') or []
    if not isinstance(ids, list) or not ids:
        return jsonify({'error': 'No report ids provided'}), 400

    deleted = 0
    for report_id in ids:
        scan_res = supabase.table('scans').select('id').eq('id', report_id).eq('user_id', user_id).limit(1).execute()
        if not scan_res.data:
            continue

        files_res = supabase.table('scan_files').select('storage_path').eq('scan_id', report_id).execute()
        for file_row in files_res.data or []:
            path = file_row.get('storage_path')
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass

        supabase.table('scans').delete().eq('id', report_id).execute()
        deleted += 1

    return jsonify({'deleted': deleted}), 200
