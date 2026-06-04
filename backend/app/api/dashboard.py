"""Dashboard Endpoints — Supabase Implementation"""
from datetime import datetime, timedelta, timezone
from flask import jsonify
from flask_jwt_extended import jwt_required
import logging
import time

from . import api_bp
from ..supabase_client import supabase
from ..utils.auth import get_current_user_id

logger = logging.getLogger('threatforge.dashboard')
SUMMARY_TTL_SECONDS = 20
_summary_cache: dict[str, tuple[float, dict]] = {}


def _cache_get(key: str):
    cached = _summary_cache.get(key)
    if not cached:
        return None
    expires_at, data = cached
    if expires_at <= time.time():
        _summary_cache.pop(key, None)
        return None
    return data


def _cache_set(key: str, data: dict):
    _summary_cache[key] = (time.time() + SUMMARY_TTL_SECONDS, data)


@api_bp.route('/dashboard/summary', methods=['GET'])
@jwt_required()
def get_dashboard_summary():
    """Get the primary dashboard payload in one request."""
    user_id = get_current_user_id()
    cache_key = f'dashboard-summary:{user_id}'
    cached = _cache_get(cache_key)
    if cached:
        return jsonify(cached), 200

    try:
        now = datetime.now(timezone.utc)
        start_date = now - timedelta(days=6)

        scans_res = supabase.table('scans').select(
            'id,status,scan_type,total_files,threats_found,duration_seconds,created_at,completed_at'
        ).eq('user_id', user_id).order('created_at', desc=True).limit(500).execute()
        scans = scans_res.data or []

        recent_res = supabase.table('scans').select(
            'id,status,scan_type,total_files,threats_found,duration_seconds,'
            'created_at,completed_at,scan_files(filename)'
        ).eq('user_id', user_id).order('created_at', desc=True).limit(4).execute()

        recent_scans = []
        for scan in recent_res.data or []:
            files = scan.get('scan_files') or []
            recent_scans.append({
                'id': scan['id'],
                'status': scan.get('status'),
                'scan_type': scan.get('scan_type'),
                'threats_found': scan.get('threats_found') or 0,
                'duration_seconds': scan.get('duration_seconds'),
                'created_at': scan.get('created_at'),
                'filename': files[0].get('filename') if files else None,
            })

        findings_res = supabase.table('findings').select(
            'id,finding_type,severity,confidence,detected_at,scans!inner(user_id)'
        ).eq('scans.user_id', user_id).order('detected_at', desc=True).limit(1000).execute()
        findings = findings_res.data or []

        total_scans = len(scans)
        total_threats = sum(scan.get('threats_found') or 0 for scan in scans)
        clean_files = sum(1 for scan in scans if (scan.get('threats_found') or 0) == 0)
        critical_alerts = sum(1 for finding in findings if finding.get('severity') == 'critical')

        activity_map = {}
        for i in range(7):
            day = (start_date + timedelta(days=i)).strftime('%Y-%m-%d')
            activity_map[day] = 0
        for scan in scans:
            created_at = (scan.get('created_at') or '')[:10]
            if created_at in activity_map:
                activity_map[created_at] += 1
        activity_dates = sorted(activity_map.keys())

        distribution = {'malware': 0, 'steganography': 0, 'network': 0, 'yara': 0, 'other': 0}
        severity_counts = {'critical': 0, 'high': 0, 'medium': 0, 'low': 0, 'info': 0}
        confidences = []
        for finding in findings:
            ftype = (finding.get('finding_type') or 'other').lower()
            distribution[ftype if ftype in distribution else 'other'] += 1
            severity = (finding.get('severity') or 'info').lower()
            if severity in severity_counts:
                severity_counts[severity] += 1
            if finding.get('confidence') is not None:
                confidences.append(finding['confidence'])

        failed = sum(1 for scan in scans if scan.get('status') == 'failed')
        network_val = round(((total_scans - failed) / total_scans) * 100) if total_scans else 95
        ai_val = round((sum(confidences) / len(confidences)) * 100) if confidences else 85
        completed = [scan for scan in scans if scan.get('status') == 'completed']
        threat_completed = [scan for scan in completed if (scan.get('threats_found') or 0) > 0]
        firewall_val = round(((len(completed) - len(threat_completed)) / len(completed)) * 100) if completed else 100

        severity_total = sum(severity_counts.values()) or 1
        breakdown = [
            {'level': label, 'count': severity_counts[key],
             'pct': round((severity_counts[key] / severity_total) * 100)}
            for key, label in (('critical', 'Critical'), ('high', 'High'), ('medium', 'Medium'), ('low', 'Low'))
        ]

        actions = []
        if severity_counts['critical']:
            actions.append({
                'id': 'critical_findings',
                'icon': 'security',
                'title': 'Resolve critical findings',
                'desc': f'{severity_counts["critical"]} critical finding(s) require review.',
                'type': 'resolve_finding',
            })
        if not actions:
            actions.append({
                'id': 'all_clear',
                'icon': 'check_circle',
                'title': 'All systems operational',
                'desc': 'No immediate actions required. Continue monitoring.',
                'type': 'info',
            })

        payload = {
            'stats': {
                'total_scans': total_scans,
                'threats_found': total_threats,
                'clean_files': clean_files,
                'critical_alerts': critical_alerts,
            },
            'activity': {
                'labels': [datetime.strptime(day, '%Y-%m-%d').strftime('%a') for day in activity_dates],
                'data': [activity_map[day] for day in activity_dates],
            },
            'threat_distribution': {
                'labels': ['Malware', 'Steganography', 'Network', 'YARA/Other'],
                'data': [
                    distribution['malware'],
                    distribution['steganography'],
                    distribution['network'],
                    distribution['yara'] + distribution['other'],
                ],
            },
            'recent_scans': recent_scans,
            'security_health': {
                'network_integrity': {
                    'value': max(0, min(network_val, 100)),
                    'label': 'Network Integrity',
                    'subtitle': 'Stable Connection' if network_val >= 80 else 'Degraded',
                },
                'ai_confidence': {
                    'value': max(0, min(ai_val, 100)),
                    'label': 'AI Model Confidence',
                    'subtitle': 'Learning Active' if ai_val >= 70 else 'Retraining Needed',
                },
                'firewall_status': {
                    'value': max(0, min(firewall_val, 100)),
                    'label': 'Firewall Status',
                    'subtitle': 'All Clear' if firewall_val >= 90 else 'Optimization Required',
                },
            },
            'severity_breakdown': {'breakdown': breakdown},
            'security_actions': {'actions': actions},
        }
        _cache_set(cache_key, payload)
        return jsonify(payload), 200

    except Exception as e:
        logger.error("Failed to get dashboard summary: %s", e)
        return jsonify({'error': 'Internal server error'}), 500


@api_bp.route('/dashboard/stats', methods=['GET'])
@jwt_required()
def get_dashboard_stats():
    """Get aggregated stats for the dashboard."""
    user_id = get_current_user_id()

    try:
        # 1. Total Scans
        total_scans_res = supabase.table('scans').select('id', count='exact', head=True)\
            .eq('user_id', user_id).execute()
        total_scans = total_scans_res.count if total_scans_res.count is not None else 0

        # 2. Threats Found & Clean Files
        scans_res = supabase.table('scans').select('threats_found').eq('user_id', user_id).execute()

        total_threats = 0
        clean_files = 0

        if scans_res.data:
            for s in scans_res.data:
                threats = s.get('threats_found', 0)
                total_threats += threats
                if threats == 0:
                    clean_files += 1

        # 3. Critical Alerts
        critical_res = supabase.table('findings').select('id, scans!inner(user_id)', count='exact', head=True)\
            .eq('severity', 'critical')\
            .eq('scans.user_id', user_id)\
            .execute()

        critical_alerts = critical_res.count if critical_res.count is not None else 0

        return jsonify({
            'total_scans': total_scans,
            'threats_found': total_threats,
            'clean_files': clean_files,
            'critical_alerts': critical_alerts
        }), 200

    except Exception as e:
        logger.error("Failed to get dashboard stats: %s", e)
        return jsonify({'error': 'Internal server error'}), 500


@api_bp.route('/dashboard/activity', methods=['GET'])
@jwt_required()
def get_dashboard_activity():
    """Get scan activity for the last 7 days."""
    user_id = get_current_user_id()

    try:
        end_date = datetime.now(timezone.utc)
        start_date = end_date - timedelta(days=6)  # 7 days inclusive

        # Fetch scans created after start_date
        scans_res = supabase.table('scans').select('created_at')\
            .eq('user_id', user_id)\
            .gte('created_at', start_date.isoformat())\
            .execute()

        # Initialize map for last 7 days
        activity_map = {}
        for i in range(7):
            day = (start_date + timedelta(days=i)).strftime('%Y-%m-%d')
            activity_map[day] = 0

        # Aggregate
        if scans_res.data:
            for s in scans_res.data:
                created_at = s['created_at'][:10]
                if created_at in activity_map:
                    activity_map[created_at] += 1

        # Format for Chart.js
        labels = []  # Mon, Tue... or dates
        data = []

        # Sort by date
        sorted_dates = sorted(activity_map.keys())
        for date_str in sorted_dates:
            dt = datetime.strptime(date_str, '%Y-%m-%d')
            labels.append(dt.strftime('%a'))  # Mon, Tue
            data.append(activity_map[date_str])

        return jsonify({
            'labels': labels,
            'data': data
        }), 200

    except Exception as e:
        logger.error("Failed to get dashboard activity: %s", e)
        return jsonify({'error': 'Internal server error'}), 500


@api_bp.route('/dashboard/threat-distribution', methods=['GET'])
@jwt_required()
def get_threat_distribution():
    """Get distribution of threats by type."""
    user_id = get_current_user_id()

    try:
        findings_res = supabase.table('findings').select('finding_type, scans!inner(user_id)')\
            .eq('scans.user_id', user_id)\
            .execute()

        dist = {
            'malware': 0,
            'steganography': 0,
            'network': 0,
            'yara': 0,
            'other': 0
        }

        if findings_res.data:
            for f in findings_res.data:
                ftype = f.get('finding_type', 'other').lower()
                if ftype in dist:
                    dist[ftype] += 1
                else:
                    dist['other'] += 1

        labels = ['Malware', 'Steganography', 'Network', 'YARA/Other']
        data = [
            dist['malware'],
            dist['steganography'],
            dist['network'],
            dist['yara'] + dist['other']
        ]

        return jsonify({
            'labels': labels,
            'data': data
        }), 200

    except Exception as e:
        logger.error("Failed to get threat distribution: %s", e)
        return jsonify({'error': 'Internal server error'}), 500


@api_bp.route('/dashboard/security-health', methods=['GET'])
@jwt_required()
def get_security_health():
    """Compute system security health gauges from real data."""
    user_id = get_current_user_id()

    try:
        # Network Integrity
        all_scans = supabase.table('scans').select('status', count='exact', head=False)\
            .eq('user_id', user_id).execute()
        total = len(all_scans.data) if all_scans.data else 0
        failed = sum(1 for s in (all_scans.data or []) if s.get('status') == 'failed')
        network_val = round(((total - failed) / total) * 100) if total > 0 else 95

        network_subtitle = 'Stable Connection' if network_val >= 80 else 'Degraded' if network_val >= 50 else 'Critical'

        # AI Model Confidence
        findings_res = supabase.table('findings').select('confidence, scans!inner(user_id)')\
            .eq('scans.user_id', user_id)\
            .not_.is_('confidence', 'null')\
            .order('detected_at', desc=True)\
            .limit(50)\
            .execute()

        if findings_res.data and len(findings_res.data) > 0:
            confidences = [f['confidence'] for f in findings_res.data if f.get('confidence') is not None]
            ai_val = round((sum(confidences) / len(confidences)) * 100) if confidences else 85
        else:
            ai_val = 85

        ai_subtitle = 'Learning Active' if ai_val >= 70 else 'Retraining Needed'

        # Firewall Status
        clean_count = sum(1 for s in (all_scans.data or []) if s.get('status') == 'completed')
        threats_count = sum(
            1 for s in (all_scans.data or [])
            if s.get('status') == 'completed'
            and s.get('threats_found', 0) > 0
        ) if all_scans.data else 0
        if clean_count > 0:
            firewall_val = round(((clean_count - threats_count) / clean_count) * 100)
        else:
            firewall_val = 100

        if firewall_val >= 90:
            firewall_subtitle = 'All Clear'
        elif firewall_val >= 50:
            firewall_subtitle = 'Optimization Required'
        else:
            firewall_subtitle = 'Action Required'

        return jsonify({
            'network_integrity': {
                'value': max(0, min(network_val, 100)),
                'label': 'Network Integrity',
                'subtitle': network_subtitle
            },
            'ai_confidence': {
                'value': max(0, min(ai_val, 100)),
                'label': 'AI Model Confidence',
                'subtitle': ai_subtitle
            },
            'firewall_status': {
                'value': max(0, min(firewall_val, 100)),
                'label': 'Firewall Status',
                'subtitle': firewall_subtitle
            },
        }), 200

    except Exception as e:
        logger.error("Failed to get security health: %s", e)
        return jsonify({'error': 'Internal server error'}), 500


@api_bp.route('/dashboard/severity-breakdown', methods=['GET'])
@jwt_required()
def get_severity_breakdown():
    """Get severity counts from actual findings."""
    user_id = get_current_user_id()

    try:
        findings_res = supabase.table('findings').select('severity, scans!inner(user_id)')\
            .eq('scans.user_id', user_id)\
            .execute()

        counts = {'critical': 0, 'high': 0, 'medium': 0, 'low': 0, 'info': 0}
        if findings_res.data:
            for f in findings_res.data:
                sev = f.get('severity', 'info').lower()
                if sev in counts:
                    counts[sev] += 1

        total = sum(counts.values()) or 1
        breakdown = [
            {'level': 'Critical', 'count': counts['critical'], 'pct': round((counts['critical'] / total) * 100)},
            {'level': 'High',     'count': counts['high'],     'pct': round((counts['high'] / total) * 100)},
            {'level': 'Medium',   'count': counts['medium'],   'pct': round((counts['medium'] / total) * 100)},
            {'level': 'Low',      'count': counts['low'],      'pct': round((counts['low'] / total) * 100)},
        ]

        return jsonify({'breakdown': breakdown}), 200

    except Exception as e:
        logger.error("Failed to get severity breakdown: %s", e)
        return jsonify({'error': 'Internal server error'}), 500


@api_bp.route('/dashboard/security-actions', methods=['GET'])
@jwt_required()
def get_security_actions():
    """Generate smart recommended security actions."""
    user_id = get_current_user_id()

    try:
        actions = []

        # 1. Check YARA rules staleness
        rules_res = supabase.table('yara_rules').select('updated_at')\
            .eq('user_id', user_id).order('updated_at', desc=True).limit(1).execute()

        if rules_res.data:
            last_update = rules_res.data[0].get('updated_at', '')
            if last_update:
                last_dt = datetime.fromisoformat(last_update.replace('Z', '+00:00'))
                days_old = (datetime.now(timezone.utc) - last_dt).days
                if days_old > 3:
                    actions.append({
                        'id': 'yara_update',
                        'icon': 'update',
                        'title': 'Update YARA rules database',
                        'desc': f'Database is {days_old} days out of date.',
                        'type': 'yara_update',
                    })
        else:
            actions.append({
                'id': 'yara_update',
                'icon': 'update',
                'title': 'Update YARA rules database',
                'desc': 'No custom YARA rules found. Consider adding some.',
                'type': 'yara_update',
            })

        # 2. Check for unresolved critical findings
        critical_res = supabase.table('findings').select('id, title, scans!inner(user_id)', count='exact', head=False)\
            .eq('severity', 'critical')\
            .eq('scans.user_id', user_id)\
            .limit(3)\
            .execute()

        if critical_res.data and len(critical_res.data) > 0:
            for finding in critical_res.data[:2]:
                actions.append({
                    'id': f'fix_{finding["id"]}',
                    'icon': 'security',
                    'title': f'Resolve: {finding.get("title", "Critical finding")}',
                    'desc': 'Critical severity finding requires immediate attention.',
                    'type': 'resolve_finding',
                })

        # 3. Check API key rotation
        keys_res = supabase.table('api_keys').select('created_at')\
            .eq('user_id', user_id).order('created_at', desc=True).limit(1).execute()

        if keys_res.data:
            key_created = keys_res.data[0].get('created_at', '')
            if key_created:
                key_dt = datetime.fromisoformat(key_created.replace('Z', '+00:00'))
                key_age = (datetime.now(timezone.utc) - key_dt).days
                if key_age > 30:
                    actions.append({
                        'id': 'rotate_keys',
                        'icon': 'vpn_key',
                        'title': 'Rotate API Keys for External Scanners',
                        'desc': f'Keys are {key_age} days old. Scheduled rotation recommended.',
                        'type': 'key_rotation',
                    })

        # Fallback if no real actions detected
        if not actions:
            actions.append({
                'id': 'all_clear',
                'icon': 'check_circle',
                'title': 'All systems operational',
                'desc': 'No immediate actions required. Continue monitoring.',
                'type': 'info',
            })

        return jsonify({'actions': actions}), 200

    except Exception as e:
        logger.error("Failed to get security actions: %s", e)
        return jsonify({'error': 'Internal server error'}), 500
