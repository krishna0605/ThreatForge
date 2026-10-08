"""Scan Endpoints — Supabase Implementation"""
import os
import uuid
from datetime import datetime, timezone
from flask import request, jsonify, current_app
from flask_jwt_extended import jwt_required
from werkzeug.utils import secure_filename

import logging

from . import api_bp
from ..supabase_client import supabase
from ..models.scan import ScanModel, ScanFileModel
from ..utils.responses import success_response
from ..utils.auth import get_current_user_id
from ..utils.paging import page_arguments
from ..services.report_research_evidence import assemble_research_evidence
from ..schemas.scans import ReviewSchema
from ..services.scan_queue import enqueue_scan_job
from ..services.scan_results import (
    detail, load_files, load_findings, load_scan, now, public_options, review_changes, worth_retrying,
)
from ..services.scan_runner import remove_upload
from ..services.scan_search import delete_scans, pagination, search
from ..services.verdict import RANGES
from ..utils.validation import validate_json

logger = logging.getLogger('threatforge.scans')

CHECK_OPTIONS = ('enable_ml', 'enable_yara', 'enable_stego', 'enable_pcap', 'enable_entropy', 'enable_pe')

ALLOWED_EXTENSIONS = {
    'exe', 'dll', 'bin', 'pdf', 'doc', 'docx', 'xls', 'xlsx',
    'zip', 'rar', '7z', 'js', 'py', 'ps1', 'bat', 'sh',
    'png', 'jpg', 'jpeg', 'gif', 'bmp', 'wav', 'mp3',
    'pcap', 'pcapng', 'csv', 'json', 'xml', 'txt',
}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@api_bp.route('/scans', methods=['POST'])
@jwt_required()
def create_scan():
    """Create a new scan with file upload."""
    user_id = get_current_user_id()

    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded. Use form field name "file"'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    if not allowed_file(file.filename):
        return jsonify({'error': f'File type not allowed. Allowed: {", ".join(sorted(ALLOWED_EXTENSIONS))}'}), 400

    # Parse options from form data
    scan_type = request.form.get('scan_type', 'full')
    options = {name: request.form.get(name, 'true').lower() == 'true' for name in CHECK_OPTIONS}
    options['yara_ruleset'] = request.form.get('yara_ruleset', 'all')
    options['priority'] = request.form.get('priority', 'normal')

    # Save file
    upload_folder = current_app.config.get('UPLOAD_FOLDER', '/tmp/uploads')
    os.makedirs(upload_folder, exist_ok=True)
    scan_id = str(uuid.uuid4())
    safe_name = secure_filename(file.filename)
    file_path = os.path.join(upload_folder, f'{scan_id}_{safe_name}')
    file.save(file_path)

    try:
        # Create DB record: Scan using Pydantic
        scan_model = ScanModel(
            id=uuid.UUID(scan_id),
            user_id=uuid.UUID(user_id),
            status='queued',
            scan_type=scan_type,
            total_files=1,
            options=options,
            created_at=datetime.now(timezone.utc)
        )
        supabase.table('scans').insert(scan_model.to_dict(exclude={'files'})).execute()

        # Create DB record: ScanFile using Pydantic
        scan_file_id = str(uuid.uuid4())
        scan_file_model = ScanFileModel(
            id=uuid.UUID(scan_file_id),
            scan_id=uuid.UUID(scan_id),
            filename=safe_name,
            file_size=os.path.getsize(file_path),
            storage_path=file_path,
            uploaded_at=datetime.now(timezone.utc)
        )
        supabase.table('scan_files').insert(scan_file_model.to_dict()).execute()

        supabase.table('activity_logs').insert({
            'user_id': user_id,
            'action': 'scan_queued',
            'resource_type': 'scan',
            'resource_id': scan_id,
            'metadata': {'filename': safe_name},
            'ip_address': request.remote_addr
        }).execute()

        enqueue_scan_job({
            'scan_id': scan_id,
            'scan_file_id': scan_file_id,
            'user_id': user_id,
            'file_path': file_path,
            'filename': safe_name,
            'ip_address': request.remote_addr,
            'options': options,
        }, current_app._get_current_object())

        return jsonify({
            'scan_id': scan_id,
            'status': 'queued',
            'filename': safe_name,
        }), 202

    except Exception as e:
        logger.error("Scan failed: %s", e)
        remove_upload(file_path)
        # Update scan status to failed
        try:
            supabase.table('scans').update({'status': 'failed'}).eq('id', scan_id).execute()
        except Exception:
            pass
        # We return the scan_id so client can poll for status 'failed'
        return jsonify({'error': 'Scan failed internal error', 'scan_id': scan_id}), 500


@api_bp.route('/scans', methods=['GET'])
@jwt_required()
def list_scans():
    """List user's scans with pagination."""
    user_id = get_current_user_id()

    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    status_filter = request.args.get('status')
    order = request.args.get('order', 'desc')

    per_page = min(per_page, 50)
    start = (page - 1) * per_page
    end = start + per_page - 1

    try:
        query = supabase.table('scans').select(f'{list_columns()},scan_files(filename)', count='exact')\
            .eq('user_id', user_id)

        if status_filter:
            query = query.eq('status', status_filter)

        # Sorting
        query = query.order('created_at', desc=(order == 'desc'))

        # Pagination
        query = query.range(start, end)

        result = query.execute()
        scans = result.data
        total_count = result.count if result.count is not None else len(scans)

        scans_data = [
            {**summary(scan), 'filename': (scan.get('scan_files') or [{}])[0].get('filename')}
            for scan in scans
        ]

        return jsonify({
            'scans': scans_data,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': total_count,
                'pages': (total_count + per_page - 1) // per_page,
                'has_next': end < total_count - 1,
                'has_prev': page > 1,
            },
        }), 200
    except Exception as e:
        logger.error("Failed to list scans: %s", e)
        return jsonify({'error': 'Internal server error'}), 500


@api_bp.route('/scans/<scan_id>', methods=['GET'])
@jwt_required()
def get_scan(scan_id):
    """Get full scan details with findings."""
    user_id = get_current_user_id()
    mode = request.args.get('mode', 'detail')

    try:
        scan = load_scan(scan_id, user_id)
        if not scan:
            return jsonify({'error': 'Scan not found'}), 404
        files = load_files(scan_id)
        if mode == 'summary':
            return jsonify(detail(scan, files)), 200

        answer = detail(scan, files, load_findings(scan_id))
        answer['research_evidence'] = assemble_research_evidence(
            scan_id, answer['findings'], answer['files'], answer['score'])
        return jsonify(answer), 200
    except Exception:
        logger.exception("Failed to get scan details")
        return jsonify({'error': 'Internal server error'}), 500


@api_bp.route('/scans/<scan_id>/retry', methods=['POST'])
@jwt_required()
def retry_scan(scan_id):
    """Run a scan again when it stopped, or when a check failed for a reason that may pass."""
    user_id = get_current_user_id()
    try:
        scan = load_scan(scan_id, user_id)
        if not scan:
            return jsonify({'error': 'Scan not found'}), 404
        if scan['status'] in ('queued', 'running'):
            return jsonify({'error': 'This scan is still running'}), 409
        if not worth_retrying(scan):
            return jsonify({'error': 'Every check that can run has already run'}), 409

        files = load_files(scan_id)
        path = files[0].get('storage_path') if files else None
        if not path or not os.path.isfile(path):
            return jsonify({'error': 'The file is no longer stored. Upload it again to scan it'}), 410

        # Only one of two requests at the same moment finds the old status.
        restarted = supabase.table('scans').update({
            'status': 'queued',
            'completed_at': None,
            'options': {**(scan.get('options') or {}), 'restarted_at': now()},
        }).eq('id', scan_id).eq('status', scan['status']).execute()
        if not restarted.data:
            return jsonify({'error': 'This scan is still running'}), 409

        os.utime(path)  # keeps the file from being tidied away while it waits
        enqueue_scan_job({
            'scan_id': scan_id,
            'scan_file_id': files[0]['id'],
            'user_id': user_id,
            'file_path': path,
            'filename': files[0]['filename'],
            'ip_address': request.remote_addr,
            'options': public_options(scan.get('options')),
            'retry': True,
        }, current_app._get_current_object())
        return jsonify({'scan_id': scan_id, 'status': 'queued'}), 202
    except Exception:
        logger.exception("Failed to run a scan again")
        return jsonify({'error': 'Internal server error'}), 500


@api_bp.route('/scans/<scan_id>/review', methods=['PUT'])
@jwt_required()
@validate_json(ReviewSchema)
def review_scan(scan_id):
    """Mark a finished scan as reviewed, with an optional note, or take that back."""
    user_id = get_current_user_id()
    review = request.validated_data
    try:
        scan = load_scan(scan_id, user_id)
        if not scan:
            return jsonify({'error': 'Scan not found'}), 404
        if scan['status'] != 'completed':
            return jsonify({'error': 'Only a finished scan can be reviewed'}), 409
        changes = review_changes(scan, review.reviewed, review.note)
        supabase.table('scans').update(changes).eq('id', scan_id).eq('user_id', user_id).execute()
        saved = detail({**scan, **changes})
        return jsonify({key: saved[key] for key in ('id', 'reviewed_at', 'review_note')}), 200
    except Exception:
        logger.exception("Failed to save a review")
        return jsonify({'error': 'Internal server error'}), 500


@api_bp.route('/scans/<scan_id>', methods=['DELETE'])
@jwt_required()
def delete_scan(scan_id):
    """Delete a scan and its files."""
    user_id = get_current_user_id()

    # Verify ownership before delete (RLS handles this too, but good to check for file deletion)
    try:
        scan_res = supabase.table('scans').select(
            'id, user_id'
        ).eq('id', scan_id).eq('user_id', user_id).single().execute()
    except Exception:
        return jsonify({'error': 'Scan not found'}), 404
    if not scan_res.data:
        return jsonify({'error': 'Scan not found'}), 404

    try:
        # Get file paths to delete from disk
        files_res = supabase.table('scan_files').select('storage_path').eq('scan_id', scan_id).execute()
        for f in files_res.data:
            path = f.get('storage_path')
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass

        # Delete from DB (Cascade will handle children: files, findings, matches)
        supabase.table('scans').delete().eq('id', scan_id).execute()

        return jsonify({'message': 'Scan deleted successfully'}), 200
    except Exception as e:
        logger.error("Failed to delete scan: %s", e)
        return jsonify({'error': 'Internal server error'}), 500


@api_bp.route('/scans/<scan_id>/report', methods=['GET'])
@jwt_required()
def get_scan_report(scan_id):
    """Get formatted report data."""
    user_id = get_current_user_id()

    try:
        stored = load_scan(scan_id, user_id)
        if not stored:
            return jsonify({'error': 'Scan not found'}), 404
        scan = detail(stored, load_files(scan_id), load_findings(scan_id))
        file = scan['files'][0] if scan['files'] else {}
        by_severity = dict.fromkeys(RANGES, 0)
        for finding in scan['findings']:
            by_severity[finding['severity']] += 1

        return jsonify({
            'report': {
                'scan_id': scan['id'],
                'generated_at': now(),
                'file': {
                    'name': file.get('filename') or 'Unknown',
                    'hash': file.get('file_hash_sha256'),
                    'size': file.get('file_size') or 0,
                    'type': file.get('mime_type'),
                },
                'summary': {
                    'status': scan['status'],
                    'score': scan['score'],
                    'verdict': scan['verdict'],
                    'complete': scan['complete'],
                    'threats_found': scan['threats_found'],
                    'duration': scan['duration_seconds'],
                    'findings_by_severity': by_severity,
                },
                'checks': scan['checks'],
                'findings': [
                    {**finding, 'type': finding['finding_type'], 'rule_matches': finding.get('rule_matches') or []}
                    for finding in scan['findings']
                ],
                'research_evidence': assemble_research_evidence(
                    scan_id, scan['findings'], scan['files'], scan['score']),
            },
        }), 200
    except Exception:
        logger.exception("Failed to generate report")
        return jsonify({'error': 'Internal server error'}), 500


@api_bp.route('/scans/<scan_id>/export/pdf', methods=['GET'])
@jwt_required()
def export_scan_pdf(scan_id):
    """PDF exports are generated client-side to avoid server PDF dependencies."""
    return success_response(
        {
            'scan_id': scan_id,
            'pdf_generation': 'client_side',
            'report_endpoint': f'/api/scans/{scan_id}/report',
        },
        message='PDF export is generated in the frontend from the scan report payload',
    )
