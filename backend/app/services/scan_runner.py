"""Background scan execution helpers."""
import logging
import uuid
from datetime import datetime, timezone

from flask import current_app

from ..models.finding import FindingModel, RuleMatchModel
from ..services.scanner import ScanOrchestrator
from ..supabase_client import supabase

logger = logging.getLogger('threatforge.scan_runner')


def perform_scan_job(job: dict):
    """Run a queued scan and persist its results."""
    scan_id = job['scan_id']
    scan_file_id = job['scan_file_id']
    user_id = job['user_id']
    file_path = job['file_path']
    safe_name = job['filename']
    options = job.get('options', {})
    request_ip = job.get('ip_address')

    try:
        supabase.table('scans').update({'status': 'running'}).eq('id', scan_id).execute()

        yara_rules = []
        if options.get('enable_yara', True):
            try:
                rules_query = supabase.table('yara_rules').select('name, rule_content, category') \
                    .eq('is_enabled', True) \
                    .or_(f"user_id.eq.{user_id},is_builtin.eq.true")

                yara_ruleset = options.get('yara_ruleset', 'all')
                if yara_ruleset and yara_ruleset != 'all':
                    rules_query = rules_query.eq('category', yara_ruleset)

                rules_res = rules_query.execute()
                if rules_res.data:
                    yara_rules = [{'name': r['name'], 'content': r['rule_content']} for r in rules_res.data]
            except Exception as e:
                logger.error("Error fetching rules: %s", e)

        orchestrator = ScanOrchestrator()
        results = orchestrator.run_scan(
            file_path=file_path,
            options={
                'enable_ml': options.get('enable_ml', True),
                'enable_yara': options.get('enable_yara', True),
                'enable_stego': options.get('enable_stego', True),
                'enable_pcap': options.get('enable_pcap', False),
                'enable_entropy': options.get('enable_entropy', True),
                'enable_pe': options.get('enable_pe', True),
            },
            yara_rules=yara_rules if options.get('enable_yara', True) else [],
            ml_service_url=current_app.config.get('ML_SERVICE_URL'),
        )

        supabase.table('scan_files').update({
            'file_hash_sha256': results['metadata'].get('sha256'),
            'mime_type': results['metadata'].get('mime_type'),
            'entropy': results.get('entropy'),
        }).eq('id', scan_file_id).execute()

        threats = 0
        findings_to_insert = []
        rule_matches_to_insert = []

        for f_data in results.get('findings', []):
            finding_id = str(uuid.uuid4())
            finding_model = FindingModel(
                id=uuid.UUID(finding_id),
                scan_id=uuid.UUID(scan_id),
                scan_file_id=uuid.UUID(scan_file_id),
                finding_type=f_data['finding_type'],
                severity=f_data['severity'],
                title=f_data['title'],
                description=f_data.get('description'),
                confidence=f_data.get('confidence'),
                details=f_data.get('details', {}),
                remediation=f_data.get('remediation'),
                detected_at=datetime.now(timezone.utc),
            )
            findings_to_insert.append(finding_model.to_dict(exclude={'rule_matches'}))

            if f_data['severity'] in ('critical', 'high', 'medium'):
                threats += 1

            if f_data['finding_type'] == 'yara' and 'match' in f_data.get('details', {}):
                match_data = f_data['details']['match']
                rule_match_model = RuleMatchModel(
                    id=uuid.uuid4(),
                    finding_id=uuid.UUID(finding_id),
                    rule_name=match_data.get('rule_name', 'unknown'),
                    matched_strings=match_data.get('matched_strings', []),
                )
                rule_matches_to_insert.append(rule_match_model.to_dict())

        if findings_to_insert:
            supabase.table('findings').insert(findings_to_insert).execute()
        if rule_matches_to_insert:
            supabase.table('rule_matches').insert(rule_matches_to_insert).execute()

        supabase.table('scans').update({
            'status': 'completed',
            'threats_found': threats,
            'duration_seconds': results.get('duration_seconds', 0),
            'completed_at': datetime.now(timezone.utc).isoformat(),
        }).eq('id', scan_id).execute()

        supabase.table('activity_logs').insert({
            'user_id': user_id,
            'action': 'scan_completed',
            'resource_type': 'scan',
            'resource_id': scan_id,
            'metadata': {'filename': safe_name, 'threats': threats},
            'ip_address': request_ip,
        }).execute()

        try:
            from ..services.notifications import notify_scan_complete, notify_threat_detected

            severities = [f.get('severity', 'low') for f in results.get('findings', [])]
            if 'critical' in severities:
                threat_level = 'critical'
            elif 'high' in severities:
                threat_level = 'high'
            elif 'medium' in severities:
                threat_level = 'medium'
            else:
                threat_level = 'clean'

            notify_scan_complete(
                user_id, scan_id, safe_name,
                len(results.get('findings', [])),
                threat_level,
                results.get('duration_seconds', 0),
            )

            if threat_level in ('critical', 'high'):
                notify_threat_detected(
                    user_id, scan_id, safe_name, threat_level, threats,
                    results.get('findings', [])[:5],
                )
        except Exception as notif_err:
            logger.warning("Notification error (non-fatal): %s", notif_err)

    except Exception as e:
        logger.error("Scan job failed for %s: %s", scan_id, e)
        try:
            supabase.table('scans').update({
                'status': 'failed',
                'completed_at': datetime.now(timezone.utc).isoformat(),
            }).eq('id', scan_id).execute()
        except Exception:
            pass
