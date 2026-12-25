"""Shows scans from before every check kept its result, as far as their findings tell.

Those scans have no score, because the rating of that time was often wrong. A check that failed
left no trace either. So only checks with a stored detail are listed, and the others are left out
instead of being called clear.
"""
from .scan_checks import CLEAR, FOUND, NAMES, OFF

HIGH_ENTROPY = 7.5
CHECK_OF = {
    'entropy': 'entropy', 'pe_header': 'program', 'yara': 'rules', 'malware': 'malware',
    'steganography': 'hidden_data', 'network': 'network', 'strings': 'strings',
}
SWITCH_OF = {
    'entropy': 'enable_entropy', 'program': 'enable_pe', 'rules': 'enable_yara',
    'malware': 'enable_ml', 'hidden_data': 'enable_stego', 'network': 'enable_pcap',
    'signature': 'enable_pe', 'known_files': 'enable_lookup',
}
STORED_UNDER = {'malware': 'ml_response', 'hidden_data': 'stego_analysis', 'strings': 'strings'}


def name_text_findings(findings: list[dict]) -> list[dict]:
    """Text was filed under randomness, because the database had no type of its own for it."""
    return [{**finding, 'finding_type': 'strings', 'check': 'strings'} if finding['details'].get('strings') else finding
            for finding in findings]


def checks_of(options: dict, files: list[dict], findings: list[dict]) -> list[dict]:
    found = {}
    for finding in findings:
        found.setdefault(CHECK_OF.get(finding['finding_type']), []).append(finding)
    entropy = files[0].get('entropy') if files else None

    checks = []
    for check_id, name in NAMES.items():
        own = found.get(check_id, [])
        if own:
            state, reason = FOUND, 'Found by an earlier version of ThreatForge.'
        elif options.get(SWITCH_OF.get(check_id)) is False:
            state, reason = OFF, 'Switched off for this scan.'
        elif check_id == 'entropy' and entropy is not None:
            state, reason = CLEAR, 'The contents do not look compressed or encrypted.'
        else:
            continue
        check = {'id': check_id, 'name': name, 'state': state, 'reason': reason}
        result = None if state == OFF else _result(check_id, own, entropy)
        if result:
            check['result'] = result
        checks.append(check)
    return checks


def _result(check_id: str, findings: list[dict], entropy: float | None) -> dict | None:
    details = [finding['details'] for finding in findings]
    if check_id == 'entropy':
        return None if entropy is None else {'entropy': float(entropy), 'limit': HIGH_ENTROPY}
    if check_id == 'rules':
        matches = [{**finding['details']['match'], 'severity': finding['severity']}
                   for finding in findings if finding['details'].get('match')]
        return {'matches': matches} if matches else None
    if check_id == 'network':
        names = _first(details, 'suspicious_domains')
        return _first(details, 'network_analysis') or ({'suspicious_dns': names} if names else None)
    return _first(details, STORED_UNDER.get(check_id))


def _first(details: list[dict], key: str | None):
    return next((detail[key] for detail in details if detail.get(key)), None)
