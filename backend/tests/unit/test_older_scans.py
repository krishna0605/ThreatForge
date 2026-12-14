"""Scans from before every check kept its result still show the details of their findings."""
from app.services import scan_results

SCAN = {'id': 'old', 'status': 'completed', 'options': {'enable_ml': True, 'enable_pcap': False}}
FILES = [{'id': 'file-1', 'filename': 'tool.exe', 'entropy': 7.86}]


def finding(kind, details, severity='medium', title='Finding'):
    return {'id': title, 'finding_type': kind, 'severity': severity, 'title': title, 'details': details}


def shown(*findings, files=FILES):
    answer = scan_results.detail(SCAN, files, list(findings))
    return answer, {check['id']: check for check in answer['checks']}


def test_details_of_old_findings_become_results_of_their_checks():
    answer, checks = shown(
        finding('malware', {'ml_response': {'label': 'malicious', 'score': 98.5}}, 'critical'),
        finding('yara', {'match': {'rule_name': 'suspicious_packer', 'matched_strings': []}}, 'high'),
        finding('pe_header', {'suspicious_apis': ['KERNEL32.DLL::VirtualProtect']}),
        finding('entropy', {'entropy': 7.86}),
        finding('entropy', {'strings': {'total_strings': 41576, 'urls': ['http://example.test']}}, 'low'),
    )
    assert checks['malware']['result']['score'] == 98.5
    assert checks['rules']['result']['matches'][0]['severity'] == 'high'
    assert checks['entropy']['result'] == {'entropy': 7.86, 'limit': 7.5}
    assert checks['strings']['result']['total_strings'] == 41576
    assert 'result' not in checks['program']
    assert answer['findings'][-1]['finding_type'] == 'strings'
    assert (answer['score'], answer['verdict']) == (None, None)


def test_a_check_without_a_trace_is_not_called_clear():
    _, checks = shown()
    assert {name: check['state'] for name, check in checks.items()} == {'entropy': 'clear', 'network': 'off'}


def test_old_traffic_keeps_its_unusual_names():
    _, checks = shown(finding('network', {'suspicious_domains': ['xkqz.example']}), files=[])
    assert checks['network']['result'] == {'suspicious_dns': ['xkqz.example']}
