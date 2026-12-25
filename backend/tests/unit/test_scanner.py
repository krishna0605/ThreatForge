"""Which checks run on which file, and what each of them reports."""
import threading

import pytest

from app.services import scanner as module
from app.services.scan_checks import NAMES, CheckFailed

PNG, JPEG = b'\x89PNG\r\n\x1a\n' + b'\x00' * 64, b'\xff\xd8\xff' + b'\x00' * 64
PROGRAM, PCAP, PCAPNG = b'MZ' + b'\x00' * 64, b'\xd4\xc3\xb2\xa1' + b'\x00' * 64, b'\x0a\x0d\x0d\x0a' + b'\x00' * 64
RANDOM = bytes(range(256)) * 16
RULE = 'rule Marker { strings: $a = "marker" condition: $a }'

SAFE = {'filename': 'sample.exe', 'label': 'safe', 'score': 3.2}
NO_HIDDEN_DATA = {'has_hidden_data': False, 'score': 4, 'attached': None, 'bits': {'checked': True, 'score': 4}}
CALM = {'packet_count': 12, 'patterns': [], 'suspicious_dns': []}


def pe(sections=(), imports=()):
    return {'is_pe': True, 'sections': list(sections), 'imports': list(imports)}


@pytest.fixture
def scan(tmp_path, monkeypatch):
    """Scan some bytes with a stand-in for the ML service, and return the result."""
    def run(data, name, options=None, rules=None, url='http://ml', answer=None, program=None, on_progress=None):
        path = tmp_path / name
        path.write_bytes(data)
        sent = []

        class Service:
            def __init__(self, base_url):
                assert base_url == 'http://ml'

            def reply(self, default):
                def send(contents, sent_name):
                    assert contents == data
                    sent.append(sent_name)
                    if isinstance(answer, Exception):
                        raise answer
                    return dict(answer or default)
                return send

            predict_file = property(lambda self: self.reply(SAFE))
            analyze_image = property(lambda self: self.reply(NO_HIDDEN_DATA))
            analyze_capture = property(lambda self: self.reply(CALM))

        monkeypatch.setattr(module, 'MLClient', Service)
        if data.startswith(b'MZ'):
            def read_program(_):
                if isinstance(program, Exception):
                    raise program
                return program or pe()
            monkeypatch.setattr(module.file_analyzer, 'read_program', read_program)
        result = module.ScanOrchestrator().run_scan(
            str(path), options, rules if callable(rules) else (lambda: rules or []), url, on_progress=on_progress)
        result['states'] = {check['id']: check['state'] for check in result['checks']}
        result['titles'] = [finding['title'] for finding in result['findings']]
        result['sent'] = sent
        return result
    return run


def check(result, check_id):
    return next(item for item in result['checks'] if item['id'] == check_id)


@pytest.mark.parametrize("data,name,ran", [
    (PROGRAM, 'tool.exe', {'program', 'malware', 'signature'}),
    (PNG, 'photo.png', {'hidden_data'}),
    (PCAP, 'traffic.pcap', {'network'}),
    (b'%PDF-1.7', 'report.pdf', set()),
    (b'hello', 'note.txt', set()),
])
def test_only_the_checks_that_fit_the_file_run(scan, data, name, ran):
    result = scan(data, name)
    always = {'file', 'entropy', 'strings'}
    assert {key for key, state in result['states'].items() if state != 'not_needed'} == always | ran
    assert len(result['checks']) == 10
    assert all(item['reason'] for item in result['checks'])
    assert (result['verdict'], result['complete'], result['score']) == ('clean', True, 0)


def test_switched_off_checks_are_named(scan):
    options = dict.fromkeys(('enable_entropy', 'enable_pe', 'enable_yara', 'enable_ml', 'enable_lookup'), False)
    states = scan(PROGRAM, 'tool.exe', options)['states']
    off = {key for key, state in states.items() if state == 'off'}
    assert off == {'entropy', 'program', 'signature', 'rules', 'malware', 'known_files'}


@pytest.mark.parametrize("data,name", [(PROGRAM, 'a.exe'), (PNG, 'a.png'), (PCAP, 'a.pcap')])
def test_a_silent_service_makes_the_result_incomplete(scan, data, name):
    for result in (
        scan(data, name, answer=CheckFailed('The analysis service could not be reached.')),
        scan(data, name, url=None),
        scan(data, name, answer={'unexpected': True}),
    ):
        assert (result['verdict'], result['complete']) == ('incomplete', False)
        assert list(result['states'].values()).count('failed') == 1


def test_the_service_never_gets_the_real_name(scan):
    assert scan(PNG, 'holiday-anna.jpg')['sent'] == ['sample.png']


def test_newer_captures_are_read_like_older_ones(scan):
    result = scan(PCAPNG, 'traffic.pcap')
    assert (result['verdict'], result['states']['network'], result['sent']) == ('clean', 'clear', ['sample.pcapng'])


def test_a_program_with_another_name(scan):
    result = scan(PROGRAM, 'invoice.pdf')
    assert result['titles'] == ['Program with a .pdf name']
    assert result['verdict'] == 'suspicious'


@pytest.mark.parametrize("data,name,severity", [
    (RANDOM, 'data.bin', 'low'),
    (b'MZ' + RANDOM, 'tool.exe', 'low'),
    (b'PK\x03\x04' + RANDOM, 'files.zip', None),
    (PCAP + RANDOM, 'traffic.pcap', None),
])
def test_random_contents_only_count_where_they_are_unusual(scan, data, name, severity):
    found = [f['severity'] for f in scan(data, name)['findings'] if f['finding_type'] == 'entropy']
    assert found == ([severity] if severity else [])


def test_packed_code_counts_but_packed_pictures_do_not(scan):
    result = scan(PROGRAM, 'tool.exe', program=pe(sections=[
        {'name': '.text', 'entropy': 7.9, 'executable': True},
        {'name': '.rsrc', 'entropy': 7.9, 'executable': False},
    ]))
    assert (result['titles'], result['score']) == (['Packed code in section .text'], 42)


def test_dense_code_and_dotnet_programs_are_not_packed(scan):
    dense = pe(sections=[{'name': '.text', 'entropy': 7.3, 'executable': True}])
    dotnet = {**pe(sections=[{'name': '.text', 'entropy': 7.99, 'executable': True}]), 'dotnet': True}
    for program in (dense, dotnet):
        assert scan(PROGRAM, 'tool.exe', program=program)['verdict'] == 'clean'


@pytest.mark.parametrize('name', ['disk.sys', 'saver.scr', 'module.pyd', 'tool'])
def test_drivers_and_modules_are_programs_too(scan, name):
    assert scan(PROGRAM, name)['states']['file'] == 'clear'


def test_notable_functions(scan):
    everyday = {'dll': 'KERNEL32.dll', 'functions': ['IsDebuggerPresent', 'GetTickCount', 'CreateProcessW']}
    injection = {'dll': 'KERNEL32.dll', 'functions': ['x'] * 30 + ['WriteProcessMemory', 'CreateRemoteThread']}
    download = {'dll': 'urlmon.dll', 'functions': ['URLDownloadToFileA', 'ShellExecuteW']}

    assert scan(PROGRAM, 'a.exe', program=pe(imports=[everyday]))['findings'] == []
    found = scan(PROGRAM, 'a.exe', program=pe(imports=[injection, download]))
    assert found['titles'] == ['Can put code into other programs', 'Can download files and start programs']
    # The stored list is shortened, the check itself sees everything.
    assert len(check(found, 'program')['result']['imports'][0]['functions']) == 20


def test_an_unreadable_program_is_a_failed_check(scan):
    result = scan(PROGRAM, 'a.exe', program=ValueError('struct error at C:/tmp/x'))
    assert result['states']['program'] == 'failed'
    assert 'C:/tmp' not in check(result, 'program')['reason']


def test_rules(scan):
    good = {'id': None, 'name': 'Marker', 'content': RULE, 'severity': 'critical'}
    broken = {'name': 'Broken', 'content': 'rule {', 'severity': 'low'}

    matched = scan(b'a marker', 'note.txt', rules=[good, broken])
    assert (matched['verdict'], matched['findings'][0]['severity']) == ('malicious', 'critical')
    assert 'Broken' in check(matched, 'rules')['reason']

    assert scan(b'nothing', 'note.txt', rules=[good])['states']['rules'] == 'clear'
    assert scan(b'nothing', 'note.txt', rules=[])['states']['rules'] == 'not_needed'
    assert scan(b'nothing', 'note.txt', rules=[broken])['verdict'] == 'incomplete'


def test_a_rule_of_ones_own_is_named(scan):
    own = {'name': 'AAS', 'content': RULE, 'severity': 'medium', 'is_builtin': False}
    [finding] = scan(b'a marker', 'note.txt', rules=[own])['findings']
    assert finding['title'] == 'Own rule matched: AAS'
    assert finding['description'].startswith('It found "marker" at byte 2. This rule comes from the owner')
    [finding] = scan(b'a marker', 'note.txt', rules=[{**own, 'is_builtin': True}])['findings']
    assert (finding['title'], finding['description']) == ('Rule matched: Marker', 'The file matches this detection rule.')


def test_rules_that_cannot_be_loaded(scan):
    def no_database():
        raise CheckFailed('The detection rules could not be loaded.')
    result = scan(b'nothing', 'note.txt', rules=no_database)
    assert (result['states']['rules'], result['verdict']) == ('failed', 'incomplete')


@pytest.mark.parametrize("label,score,severity,verdict", [
    ('safe', 41, None, 'clean'), ('suspicious', 52, 'medium', 'suspicious'), ('suspicious', 71, 'high', 'suspicious'),
    ('malicious', 95, 'critical', 'malicious'),
])
def test_the_malware_model_counts_by_itself(scan, label, score, severity, verdict):
    result = scan(PROGRAM, 'a.exe', answer={'label': label, 'score': score, 'reasons': ['Few functions are listed']})
    assert ([f['severity'] for f in result['findings']], result['verdict']) == ([severity] if severity else [], verdict)
    if severity:
        assert result['findings'][0]['description'].endswith('Few functions are listed.')


GENUINE = {'state': 'genuine', 'signer': 'Example Ltd'}


@pytest.mark.parametrize('answer,titles,verdict,note', [
    (GENUINE, [], 'clean', 'Signed by Example Ltd and not changed since.'),
    ({**GENUINE, 'not_covered': 1200}, [], 'clean', '1,200 bytes were added later'),
    ({**GENUINE, 'withdrawn_at': '2026-12-01'}, [], 'clean', 'withdrawn later'),
    ({'state': 'unknown', 'signer': 'Example Ltd'}, [], 'clean', 'no known authority confirms that'),
    ({'state': 'none'}, [], 'clean', 'The program is not signed.'),
    ({'state': 'changed', 'signer': 'Example Ltd'}, ['Changed after it was signed'], 'suspicious', 'changed'),
    ({'state': 'withdrawn', 'signer': None}, ['Signed with a withdrawn certificate'], 'suspicious', 'withdrawn'),
])
def test_signatures(scan, monkeypatch, answer, titles, verdict, note):
    monkeypatch.setattr(module.signature, 'check', lambda path, data, online: answer)
    result = scan(PROGRAM, 'tool.exe')
    assert (result['titles'], result['verdict']) == (titles, verdict)
    assert note in check(result, 'signature')['reason']


@pytest.mark.parametrize('problem,state', [
    (module.signature.ToolMissing(), 'not_needed'), (module.subprocess.TimeoutExpired('tool', 1), 'failed'), (OSError(), 'failed'),
])
def test_a_signature_that_cannot_be_checked(scan, monkeypatch, problem, state):
    monkeypatch.setattr(module.signature, 'check', lambda *arguments: (_ for _ in ()).throw(problem))
    assert scan(PROGRAM, 'tool.exe')['states']['signature'] == state


def test_public_lists(scan, monkeypatch):
    listed = {'asked': ['One', 'Two'], 'malware': None, 'software': None}
    monkeypatch.setattr(module.public_lists, 'allowed', lambda: True)
    monkeypatch.setattr(module.known_files, 'look_up', lambda sha256, program: listed)
    assert check(scan(PROGRAM, 'a.exe'), 'known_files')['reason'].startswith('Not in these lists: One, Two.')
    assert scan(PNG, 'a.png')['states']['known_files'] == 'not_needed'

    listed = {**listed, 'software': {'list': 'One', 'name': '7-Zip', 'version': '26.06'}}
    assert check(scan(PROGRAM, 'a.exe'), 'known_files')['reason'] == 'Known software: 7-Zip 26.06. Listed by One.'

    listed = {**listed, 'software': None, 'malware': {'list': 'One', 'reported_by': 'somebody'}}
    result = scan(b'%PDF-1.7', 'a.pdf')
    assert (result['titles'], result['verdict'], result['score']) == (['Known as malware'], 'malicious', 94)
    assert result['findings'][0]['description'] == 'One lists exactly this file as malware, reported by somebody.'

    def silent(*arguments):
        raise module.public_lists.ListUnavailable('silent')
    monkeypatch.setattr(module.known_files, 'look_up', silent)
    result = scan(PROGRAM, 'a.exe')
    assert (result['states']['known_files'], result['verdict']) == ('not_needed', 'clean')


def test_powerful_functions_alone_do_not_make_a_program_suspicious(scan):
    windows = {'dll': 'KERNEL32.dll', 'functions': ['WriteProcessMemory', 'CreateRemoteThread', 'VirtualAllocEx']}
    result = scan(PROGRAM, 'a.dll', program=pe(imports=[windows]))
    assert (result['titles'], result['verdict']) == (['Can put code into other programs'], 'clean')


def test_checks_run_beside_each_other_but_keep_their_order(scan):
    seen = []
    rules_started = threading.Event()

    class Slow(dict):
        """An answer that only arrives once the last check here has begun."""
        def __bool__(self):
            assert rules_started.wait(5), 'the service was asked too late'
            return True

    def load_rules():
        rules_started.set()
        return [{'name': 'Marker', 'content': RULE, 'severity': 'high'}]

    result = scan(PROGRAM + b'marker', 'a.exe', rules=load_rules, answer=Slow(label='malicious', score=90), on_progress=seen.append)
    assert [item['id'] for item in result['checks']] == list(NAMES)
    assert [finding['check'] for finding in result['findings']] == ['rules', 'malware']
    assert len(seen) == 10 and seen[-1]['malware'] == 'found' and 'malware' not in seen[0]


def hidden(kind=None, score=0):
    """What the service says about a picture with an attachment, or with data in its lowest bits."""
    attached = {'kind': kind, 'size': 2048, 'at': 900} if kind else None
    bits = {'checked': True, 'score': score, 'share': 0.31, 'room': 5120}
    return {'has_hidden_data': True, 'score': max(score, 75 if kind else 0), 'attached': attached, 'bits': bits}


@pytest.mark.parametrize("answer,severities,title", [
    (hidden('zip archive'), ['medium'], 'The picture has an attachment: zip archive'),
    (hidden('Windows program'), ['high'], 'The picture has an attachment: Windows program'),
    (hidden(score=62), ['medium'], 'Data may be hidden in the colors of this picture'),
    (hidden(score=91), ['high'], 'Data may be hidden in the colors of this picture'),
])
def test_hidden_data(scan, answer, severities, title):
    result = scan(PNG, 'photo.png', answer=answer)
    assert [f['severity'] for f in result['findings']] == severities
    assert result['titles'] == [title]


def test_says_when_the_colors_of_a_picture_cannot_be_checked(scan):
    reason = 'JPEG compression changes the lowest bits, so they say nothing.'
    result = scan(JPEG, 'photo.jpg', answer={
        'has_hidden_data': False, 'score': 0, 'attached': {'kind': 'video', 'size': 9000, 'at': 10}, 'bits': {'checked': False, 'reason': reason}})
    assert result['findings'] == [] and reason in check(result, 'hidden_data')['reason']


def pattern(kind, attack_like=None, **more):
    return {'kind': kind, 'title': '203.0.113.66 tried 400 ports of 192.168.1.5', 'attack_like': attack_like,
            'from': ['203.0.113.66'], 'to': ['192.168.1.5'], 'connections': 400, 'seconds': 4.0, **more}


def test_network_findings(scan):
    result = scan(PCAP, 'a.pcap', answer={
        'packet_count': 1405, 'suspicious_dns': ['xk2vq9wz7tplm4.com'],
        'patterns': [pattern('port_scan'), pattern('password_guessing', 0.1), pattern('flood', 0.9, **{'from': ['203.0.113.66', '203.0.113.67']})],
    })
    assert [f['severity'] for f in result['findings']] == ['high', 'medium', 'high', 'low']
    assert result['titles'] == ['Port scan from 203.0.113.66', 'Password guessing from 203.0.113.66',
                                'Flood of traffic from 203.0.113.66 and others', '1 website name that looks made up']
    assert '90% of these connections resemble recorded attacks' in result['findings'][2]['description']
    assert [f['confidence'] for f in result['findings'][:3]] == [0.5, 0.9, 0.9]
    assert check(result, 'network')['reason'] == '1,405 packets read.'


@pytest.mark.parametrize("data,answer", [
    (PNG, {'has_hidden_data': True, 'confidence': 0.4}), (PCAP, {'packet_count': 3, 'is_anomalous': False}), (PCAP, {'patterns': []}),
])
def test_an_answer_in_an_unknown_form_is_a_failed_check(scan, data, answer):
    result = scan(data, 'file.bin', answer=answer)
    assert result['verdict'] == 'incomplete' and 'failed' in result['states'].values()


@pytest.mark.parametrize("text,severity", [
    (b'see https://example.test/page', 'info'), (b'run powershell now', 'low'), (b'an ordinary sentence', None),
])
def test_text_in_the_file(scan, text, severity):
    found = [f['severity'] for f in scan(text, 'note.txt')['findings']]
    assert found == ([severity] if severity else [])


def test_results_are_safe_to_store():
    tidied = module.tidy({'name': 'a\x00b', 'long': 'x' * 5000, 'many': list(range(500)), 'bad': float('nan')})
    assert tidied == {'name': 'ab', 'long': 'x' * 1000, 'many': list(range(100)), 'bad': None}
