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
from ..services.report_research_evidence import assemble_research_evidence
from ..services.scan_queue import enqueue_scan_job
from ..services.scan_runner import remove_upload

logger = logging.getLogger('threatforge.scans')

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
    enable_ml = request.form.get('enable_ml', 'true').lower() == 'true'
    enable_yara = request.form.get('enable_yara', 'true').lower() == 'true'
    enable_stego = request.form.get('enable_stego', 'true').lower() == 'true'
    enable_pcap = request.form.get('enable_pcap', 'false').lower() == 'true'
    enable_entropy = request.form.get('enable_entropy', 'true').lower() == 'true'
    enable_pe = request.form.get('enable_pe', 'true').lower() == 'true'
    yara_ruleset = request.form.get('yara_ruleset', 'all')
    priority = request.form.get('priority', 'normal')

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
            options={
                'enable_ml': enable_ml, 'enable_yara': enable_yara,
                'enable_stego': enable_stego, 'enable_pcap': enable_pcap,
                'enable_entropy': enable_entropy, 'enable_pe': enable_pe,
                'yara_ruleset': yara_ruleset, 'priority': priority,
            },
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
            'options': {
                'enable_ml': enable_ml,
                'enable_yara': enable_yara,
                'enable_stego': enable_stego,
                'enable_pcap': enable_pcap,
                'enable_entropy': enable_entropy,
                'enable_pe': enable_pe,
                'yara_ruleset': yara_ruleset,
                'priority': priority,
            },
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
        query = supabase.table('scans').select('*, scan_files(filename)', count='exact')\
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

        # Format response
        scans_data = []
        for s in scans:
            filename = None
            if s.get('scan_files') and len(s['scan_files']) > 0:
                filename = s['scan_files'][0]['filename']

            scans_data.append({
                'id': s['id'],
                'status': s['status'],
                'scan_type': s['scan_type'],
                'total_files': s['total_files'],
                'threats_found': s['threats_found'],
                'duration_seconds': s['duration_seconds'],
                'filename': filename,
                'created_at': s['created_at'],
                'completed_at': s['completed_at']
            })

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

    # Fetch scan, files, findings, and matches in parallel or joined query
    # Supabase Join: scan -> scan_files, scan -> findings -> rule_matches
    # NOTE: Deep nesting in one query can be tricky. We'll do a few queries for simplicity and safety.

    # 1. Get Scan
    try:
        scan_res = supabase.table('scans').select('*').eq('id', scan_id).eq('user_id', user_id).single().execute()
    except Exception:
        return jsonify({'error': 'Scan not found'}), 404
    if not scan_res.data:
        return jsonify({'error': 'Scan not found'}), 404
    scan = scan_res.data

    if mode == 'summary':
        files_res = supabase.table('scan_files').select(
            'id,filename,file_size,file_hash_sha256,mime_type,entropy'
        ).eq('scan_id', scan_id).limit(1).execute()
        return jsonify({
            'id': scan['id'],
            'status': scan['status'],
            'scan_type': scan['scan_type'],
            'total_files': scan['total_files'],
            'threats_found': scan['threats_found'],
            'duration_seconds': scan['duration_seconds'],
            'options': scan['options'],
            'created_at': scan['created_at'],
            'completed_at': scan['completed_at'],
            'files': files_res.data or [],
            'findings': [],
        }), 200

    try:
        # 2. Get Files
        files_res = supabase.table('scan_files').select('*').eq('scan_id', scan_id).execute()
        files = files_res.data

        # 3. Get Findings & Matches
        # We can fetch findings and join rule_matches
        findings_res = supabase.table('findings').select('*, rule_matches(rule_name, matched_strings)')\
            .eq('scan_id', scan_id).execute()
        findings_data = findings_res.data

        # Format Response
        formatted_findings = []
        for f in findings_data:
            f_dict = {
                'id': f['id'],
                'finding_type': f['finding_type'],
                'severity': f['severity'],
                'title': f['title'],
                'description': f['description'],
                'confidence': f['confidence'],
                'details': f['details'],
                'remediation': f['remediation'],
                'detected_at': f['detected_at']
            }
            if f.get('rule_matches'):
                f_dict['rule_matches'] = f['rule_matches']
            formatted_findings.append(f_dict)

        return jsonify({
            'id': scan['id'],
            'status': scan['status'],
            'scan_type': scan['scan_type'],
            'total_files': scan['total_files'],
            'threats_found': scan['threats_found'],
            'duration_seconds': scan['duration_seconds'],
            'options': scan['options'],
            'created_at': scan['created_at'],
            'completed_at': scan['completed_at'],
            'files': files,
            'findings': formatted_findings,
            'research_evidence': assemble_research_evidence(scan_id, formatted_findings, files),
        }), 200
    except Exception as e:
        logger.error("Failed to get scan details: %s", e)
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
        # Re-use logic or query explicitly
        # 1. Get Scan
        scan_res = supabase.table('scans').select('*').eq('id', scan_id).eq('user_id', user_id).single().execute()
        if not scan_res.data:
            return jsonify({'error': 'Scan not found'}), 404
        scan = scan_res.data

        files_res = supabase.table('scan_files').select('*').eq('scan_id', scan_id).limit(1).execute()
        first_file = files_res.data[0] if files_res.data else None

        findings_res = supabase.table('findings') \
            .select('*, rule_matches(rule_name, matched_strings)') \
            .eq('scan_id', scan_id).execute()
        findings = findings_res.data

        findings_by_severity = {'critical': 0, 'high': 0, 'medium': 0, 'low': 0, 'info': 0}
        findings_list = []

        for f in findings:
            sev = f.get('severity', 'info')
            findings_by_severity[sev] = findings_by_severity.get(sev, 0) + 1
            findings_list.append({
                'id': f.get('id'),
                'type': f['finding_type'],
                'finding_type': f['finding_type'],
                'severity': sev,
                'title': f['title'],
                'description': f['description'],
                'remediation': f['remediation'],
                'confidence': f['confidence'],
                'details': f.get('details') or {},
                'rule_matches': f.get('rule_matches') or [],
            })

        return jsonify({
            'report': {
                'scan_id': scan['id'],
                'generated_at': datetime.now(timezone.utc).isoformat(),
                'file': {
                    'name': first_file['filename'] if first_file else 'Unknown',
                    'hash': first_file['file_hash_sha256'] if first_file else None,
                    'size': first_file['file_size'] if first_file else 0,
                    'type': first_file['mime_type'] if first_file else None,
                },
                'summary': {
                    'status': scan['status'],
                    'threats_found': scan['threats_found'],
                    'duration': scan['duration_seconds'],
                    'findings_by_severity': findings_by_severity,
                },
                'findings': findings_list,
                'research_evidence': assemble_research_evidence(
                    scan_id,
                    findings_list,
                    [first_file] if first_file else [],
                ),
            },
        }), 200
    except Exception as e:
        logger.error("Failed to generate report: %s", e)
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
