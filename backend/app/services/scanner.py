"""Runs every check on one file and works out the result."""
import hashlib
import math
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import Any, Callable

from . import file_analyzer, file_kind, known_files, public_lists, signature
from .ml_client import MLClient
from .scan_checks import CheckFailed, CheckList, CheckNotNeeded, NOT_NEEDED, OFF
from .verdict import RANGES, decide
from .weighing import PACKED, weigh
from .yara_engine import YARA_AVAILABLE, YaraEngine

if YARA_AVAILABLE:
    import yara

HIGH_ENTROPY = 7.5
PACKED_SECTION_ENTROPY = 7.5  # code itself stays below 7, and packed code is close to 8
# Drivers, screen savers, control panels and other files that are programs, whatever they are called
PROGRAM_EXTENSIONS = {
    '', '.exe', '.dll', '.bin', '.sys', '.scr', '.cpl', '.ocx', '.drv', '.com', '.efi', '.ax', '.acm', '.tsp', '.mui',
    '.pyd', '.node',
}

# Functions used to put code into another program, or to fetch and start one. A trailing
# A or W (the two text versions of a Windows function) is ignored.
INJECTION_FUNCTIONS = {
    'VirtualAllocEx', 'WriteProcessMemory', 'CreateRemoteThread', 'NtUnmapViewOfSection',
    'QueueUserAPC', 'SetThreadContext', 'SetWindowsHookEx',
}
DOWNLOAD_FUNCTIONS = {'URLDownloadToFile', 'InternetOpen', 'HttpSendRequest'}
START_FUNCTIONS = {'WinExec', 'ShellExecute', 'ShellExecuteEx', 'CreateProcess'}

# The scale of the analysis service.
SUSPICIOUS_FROM, ALMOST_MALICIOUS_FROM, MALICIOUS_FROM = 50, 65, 80
MOST_PATTERNS = 10
ATTACKS = {
    'port_scan': ('Port scan', 'Find out who runs this device. Close the ports that nobody outside needs.'),
    'address_scan': ('Search for other computers',
                     'Check the device that searches. Harmful programs do this to spread.'),
    'flood': ('Flood of traffic', 'Limit how much one address may send, or block it in the firewall.'),
    'password_guessing': ('Password guessing', 'Block the address, and check whether one of the sign-ins worked.'),
}

# Nobody publishes lists of these.
NEVER_LISTED = {file_kind.IMAGE, file_kind.CAPTURE, file_kind.MEDIA}

SWITCHED_OFF = 'Switched off for this scan.'


class ScanOrchestrator:
    """Runs the checks. A check that fails never stops the others."""

    def __init__(self):
        self.yara_engine = YaraEngine()

    def run_scan(self, file_path: str, options: dict[str, Any] | None = None,
                 load_rules: Callable[[], list[dict]] | None = None,
                 ml_service_url: str | None = None,
                 filename: str | None = None,
                 on_progress: Callable[[dict[str, str]], None] | None = None) -> dict[str, Any]:
        """Check a file.

        `load_rules` returns the detection rules to use, and may raise CheckFailed.
        `on_progress` is told after every check how the checks so far ended.
        """
        started = time.monotonic()
        options = options or {}
        filename = filename or os.path.basename(file_path)
        with open(file_path, 'rb') as f:
            data = f.read()
        kind = file_kind.detect_kind(data, filename)
        checks = CheckList(on_progress)
        is_program = kind['kind'] == file_kind.PROGRAM and data.startswith(b'MZ')

        online = options.get('enable_lookup', True) and public_lists.allowed()

        # Others answer these questions: the analysis service, public lists and a program of its own.
        # They are asked first and work meanwhile.
        elsewhere, here = [], []
        for check_id, option, wanted, reason, work, where in (
            ('malware', 'enable_ml', is_program, 'Only for Windows programs.',
             lambda: self._check_malware(data, ml_service_url, kind), elsewhere),
            ('hidden_data', 'enable_stego', kind['kind'] == file_kind.IMAGE, 'Only for images.',
             lambda: self._check_image(data, ml_service_url, kind), elsewhere),
            ('network', 'enable_pcap', kind['kind'] == file_kind.CAPTURE, 'Only for network captures.',
             lambda: self._check_capture(data, ml_service_url, kind), elsewhere),
            ('signature', 'enable_pe', is_program, 'Only for Windows programs.',
             lambda: self._check_signature(file_path, data, online), elsewhere),
            ('known_files', 'enable_lookup', kind['kind'] not in NEVER_LISTED,
             'Not for pictures, sound and network captures.',
             lambda: self._check_known_files(data, is_program), elsewhere),
            ('file', None, True, '', lambda: self._check_file(data, filename, kind), here),
            ('entropy', 'enable_entropy', True, '', lambda: self._check_entropy(data, kind), here),
            ('program', 'enable_pe', is_program, 'Only for Windows programs.', lambda: self._check_program(data), here),
            ('strings', None, True, '', lambda: self._check_strings(data), here),
        ):
            if option and not options.get(option, True):
                checks.skip(check_id, OFF, SWITCHED_OFF)
            elif not wanted:
                checks.skip(check_id, NOT_NEEDED, reason)
            else:
                where.append((check_id, work))

        with ThreadPoolExecutor(max_workers=len(elsewhere) or 1) as beside:
            asked = [beside.submit(checks.run, check_id, work) for check_id, work in elsewhere]
            results = {check_id: checks.run(check_id, partial(off_the_loop, work)) for check_id, work in here}
            if options.get('enable_yara', True):
                checks.run('rules', lambda: self._check_rules(data, load_rules))
            else:
                checks.skip('rules', OFF, SWITCHED_OFF)
            for answer in asked:
                answer.result()

        checks.sort()
        weigh(checks.checks, checks.findings)
        findings = tidy(checks.findings)
        return {
            'metadata': results['file'] or {},
            'entropy': (results.get('entropy') or {}).get('entropy'),
            'kind': kind['kind'],
            'kind_label': kind['label'],
            'findings': findings,
            'checks': tidy(checks.checks),
            'duration_seconds': round(time.monotonic() - started, 2),
            **decide(findings, checks.checks),
        }

    # Each check below returns (result, findings, note).

    def _check_file(self, data, filename, kind):
        details = {'filename': filename, 'kind': kind['label'], **file_analyzer.describe(data)}
        extension = os.path.splitext(filename)[1].lower()
        if kind['kind'] != file_kind.PROGRAM or extension in PROGRAM_EXTENSIONS:
            return details, [], f"{kind['label']}, recognized by its contents."
        return details, [{
            'finding_type': 'pe_header',
            'severity': 'high',
            'title': f'Program with a {extension} name',
            'description': f'The name ends in {extension}, but the contents are a program.',
            'confidence': 0.8,
            'details': {'extension': extension, 'kind': kind['label']},
            'remediation': 'Do not open this file. Ask the sender what it is.',
        }], 'The name does not match the contents.'

    def _check_entropy(self, data, kind):
        entropy = file_analyzer.entropy_of(data)
        result = {'entropy': entropy, 'limit': HIGH_ENTROPY}
        if kind['kind'] in file_kind.LOOKS_RANDOM:
            return result, [], 'Files of this kind normally look random, so the value says little here.'
        if entropy <= HIGH_ENTROPY:
            return result, [], 'The contents do not look compressed or encrypted.'
        return result, [{
            'finding_type': 'entropy',
            # Pictures inside a program look random too. Packed code is found by its section.
            'severity': 'low',
            'title': f'Contents look packed or encrypted ({entropy:.2f} of 8)',
            'description': 'Nearly every byte value appears equally often, as in packed or encrypted data.',
            'confidence': 0.3,
            'details': result,
            'remediation': 'Find out whether the file was packed on purpose. This alone does not make it harmful.',
        }], 'The contents look packed or encrypted.'

    def _check_program(self, data):
        try:
            program = file_analyzer.read_program(data)
        except Exception as error:
            raise CheckFailed('The structure of this program could not be read.', can_retry=False) from error
        if not program['is_pe']:
            return {'is_pe': False}, [], 'Starts like a Windows program, but has no valid program structure.'

        findings = []
        # .NET programs keep their pictures next to their code, so the value says nothing there.
        packed = [] if program.get('dotnet') else [
            section for section in program['sections']
            if section['executable'] and section['entropy'] > PACKED_SECTION_ENTROPY]
        if packed:
            names = [section['name'] or '(no name)' for section in packed]
            findings.append({
                'finding_type': 'pe_header',
                'severity': 'high',  # what it counts for depends on the other checks, see weighing.py
                'title': f"Packed code in section{'' if len(names) == 1 else 's'} {' and '.join(names[:3])}",
                'description': 'The program code is packed or encrypted, so its real contents stay hidden '
                               'until it runs.',
                'details': {PACKED: packed},
                'remediation': 'Find out where the program comes from. Unpack it and scan the result if you can.',
            })

        groups = self._notable_functions(program['imports'])
        # Only worth a note: Windows itself, debuggers and accessibility tools do this too. Whether
        # the program as a whole looks harmful is what the malware model decides.
        if len(groups['injection']) >= 2:
            findings.append(self._function_finding(
                'low', 'Can put code into other programs', groups['injection']))
        if groups['download'] and groups['start']:
            findings.append(self._function_finding(
                'low', 'Can download files and start programs', groups['download'] + groups['start']))

        result = {
            **program,
            'import_count': sum(len(library['functions']) for library in program['imports']),
            'imports': [{**library, 'functions': library['functions'][:20]} for library in program['imports']],
        }
        return result, findings, f"{len(program['sections'])} sections, {len(program['imports'])} libraries."

    @staticmethod
    def _notable_functions(imports) -> dict[str, list[str]]:
        groups = {'injection': [], 'download': [], 'start': []}
        for library in imports:
            for function in library['functions']:
                plain = function[:-1] if function[-1:] in ('A', 'W') else function
                for group, names in (('injection', INJECTION_FUNCTIONS), ('download', DOWNLOAD_FUNCTIONS),
                                     ('start', START_FUNCTIONS)):
                    if function in names or plain in names:
                        groups[group].append(f"{library['dll']}::{function}")
        return groups

    @staticmethod
    def _function_finding(severity, title, functions):
        return {
            'finding_type': 'pe_header',
            'severity': severity,
            'title': title,
            'description': 'The program uses Windows functions that make this possible. '
                           'Installers and security tools use them too.',
            'confidence': 0.4,
            'details': {'suspicious_apis': functions},
            'remediation': 'Check that the program comes from a source you trust.',
        }

    def _check_rules(self, data, load_rules):
        rules = load_rules() if load_rules else []
        if not rules:
            raise CheckNotNeeded('No detection rules are switched on.')
        if not YARA_AVAILABLE:
            raise CheckFailed('The rule engine is not installed on the server.')
        try:
            matches, unreadable = off_the_loop(lambda: self.yara_engine.match_rules(rules, data))
        except yara.TimeoutError as error:
            raise CheckFailed('The detection rules took too long on this file.', can_retry=False) from error
        except yara.Error as error:
            raise CheckFailed('The detection rules could not be run on this file.') from error
        if len(unreadable) == len(rules):
            raise CheckFailed('None of the detection rules can be read.', can_retry=False)

        used = len(rules) - len(unreadable)
        note = f"{len(matches)} of {used} rule{'' if used == 1 else 's'} matched."
        if unreadable:
            note += f" Left out because they cannot be read: {', '.join(unreadable[:5])}."
        result = {'rules_used': used, 'unreadable_rules': unreadable, 'matches': matches}
        return result, [{
            'finding_type': 'yara',
            'severity': match['severity'] if match['severity'] in RANGES else 'medium',
            'title': f"Own rule matched: {match['namespace']}" if match['own']
                     else f"Rule matched: {match['rule_name']}",
            'description': _what_matched(match),
            'details': {'match': match},
            'remediation': 'Read what the rule looks for, and keep the file apart until you know what it is.',
        } for match in matches], note

    def _check_signature(self, path, data, online):
        try:
            answer = signature.check(path, data, online)
        except signature.ToolMissing as error:
            raise CheckNotNeeded('This server has no tool to check signatures.') from error
        except (OSError, subprocess.SubprocessError) as error:
            raise CheckFailed('The signature could not be read.') from error
        state, signer = answer['state'], answer.get('signer') or 'an unnamed publisher'
        if state == signature.NONE:
            return answer, [], 'The program is not signed. Many honest programs are not.'
        if state == signature.UNKNOWN:
            return answer, [], f'Signed by {signer}, but no known authority confirms that.'
        if state == signature.GENUINE:
            note = f'Signed by {signer} and not changed since.'
            if answer.get('not_covered'):
                note += f" {answer['not_covered']:,} bytes were added later and are not covered."
            if answer.get('withdrawn_at'):
                note += ' The certificate was withdrawn later, which does not affect this signature.'
            return answer, [], note
        changed = state == signature.CHANGED
        return answer, [{
            'finding_type': 'pe_header',
            'severity': 'high',
            'title': 'Changed after it was signed' if changed else 'Signed with a withdrawn certificate',
            'description': f'{signer} signed this program, but it is not the same file any more. '
                           'Something in it was replaced or added.' if changed else
                           f'The certificate of {signer} had been taken back by its authority. '
                           'This happens when a certificate was stolen or misused.',
            'confidence': 0.8,
            'details': {'signature': answer},
            'remediation': 'Do not run it. Download the program again from the website of its maker.',
        }], 'The file was changed after it was signed.' if changed else 'The certificate had been withdrawn.'

    def _check_known_files(self, data, is_program):
        if not public_lists.allowed():
            raise CheckNotNeeded('This server does not ask public lists.')
        try:
            answer = known_files.look_up(hashlib.sha256(data).hexdigest(), data if is_program else None)
        except public_lists.ListUnavailable as error:
            raise CheckNotNeeded('The public lists did not answer. The result does not depend on them.') from error
        if answer['malware']:
            by = answer['malware'].get('reported_by')
            return answer, [{
                'finding_type': 'malware',
                'severity': 'critical',
                'title': 'Known as malware',
                'description': f"{answer['malware']['list']} lists exactly this file as malware"
                               f"{f', reported by {by}' if by else ''}.",
                'confidence': 0.7,
                'details': {'known_file': answer['malware']},
                'remediation': 'Do not open this file. Delete it, and check the device it came from.',
            }], 'A public list names this file as malware.'
        software = answer['software']
        if software:
            name = ' '.join(filter(None, (software.get('name'), software.get('version')))) or 'published software'
            return answer, [], f"Known software: {name}. Listed by {software['list']}."
        return answer, [], f"Not in these lists: {', '.join(answer['asked'])}. That is normal for new and rare files."

    def _check_malware(self, data, ml_service_url, kind):
        answer = self._service(ml_service_url).predict_file(data, f"sample{kind['extension']}")
        answer.pop('filename', None)
        label, score = answer.get('label'), answer.get('score')
        if label not in ('safe', 'suspicious', 'malicious') or not isinstance(score, (int, float)):
            raise CheckFailed('The analysis service sent an answer that could not be read.')
        note = f'The model rates this program {score:.0f} of 100.'
        if label == 'safe':
            return answer, [], note
        reasons = answer.get('reasons') or []
        return answer, [{
            'finding_type': 'malware',
            'severity': 'critical' if label == 'malicious' else 'high' if score >= ALMOST_MALICIOUS_FROM else 'medium',
            'title': 'Looks like malware' if label == 'malicious' else 'Resembles malware in some ways',
            'description': f"{note} {'. '.join(reasons)}{'.' if reasons else ''}".strip(),
            'confidence': min(max(score / 100, 0), 1),
            'details': {'ml_response': answer},
            'remediation': 'Do not run this program until you know where it comes from.',
        }], note

    def _check_image(self, data, ml_service_url, kind):
        answer = self._service(ml_service_url).analyze_image(data, f"sample{kind['extension']}")
        answer.pop('filename', None)
        bits, attached = answer.get('bits'), answer.get('attached')
        if not isinstance(answer.get('has_hidden_data'), bool) or not isinstance(bits, dict):
            raise CheckFailed('The analysis service sent an answer that could not be read.')

        findings = []
        if answer['has_hidden_data'] and attached and answer['score'] > bits.get('score', 0):
            findings.append({
                'finding_type': 'steganography',
                'severity': 'high' if 'program' in attached['kind'] else 'medium',
                'confidence': 0.8 if 'program' in attached['kind'] else 0.5,
                'title': f"The picture has an attachment: {attached['kind']}",
                'description': f"{attached['size']:,} bytes follow after the end of the picture. Programs that show "
                               'pictures skip them, so nobody sees that they are there.',
                'details': {'attached': attached},
                'remediation': 'Ask where the picture comes from. '
                               'The attached part can be cut off and scanned on its own.',
            })
        if (bits.get('score') or 0) >= SUSPICIOUS_FROM:
            findings.append({
                'finding_type': 'steganography',
                'severity': 'high' if bits['score'] >= MALICIOUS_FROM else 'medium',
                'title': 'Data may be hidden in the colors of this picture',
                'description': f"About {bits['share']:.0%} of the lowest bits look replaced. That leaves room for "
                               f"{bits['room']:,} bytes that the eye cannot see.",
                'confidence': min(bits['score'] / 100, 1),
                'details': {'bits': bits},
                'remediation': 'Compare it with the original picture, or examine it with a dedicated tool.',
            })
        if findings:
            return answer, findings, 'There are signs of hidden data.'
        if bits.get('checked'):
            return answer, [], 'No signs of hidden data.'
        reason = bits.get('reason') or 'unknown reason.'
        return answer, [], f'Nothing is attached. The colors cannot be checked: {reason}'

    def _check_capture(self, data, ml_service_url, kind):
        answer = self._service(ml_service_url).analyze_capture(data, f"sample{kind['extension']}")
        answer.pop('filename', None)
        patterns = answer.get('patterns')
        if not isinstance(answer.get('packet_count'), int) or not isinstance(patterns, list):
            raise CheckFailed('The analysis service sent an answer that could not be read.')

        findings = []
        for pattern in patterns[:MOST_PATTERNS]:
            title, advice = ATTACKS.get(
                pattern['kind'], ('Unusual traffic', 'Look at which device made the connections, and why.'))
            similar = pattern.get('attack_like')
            sure = similar is None or similar >= 0.5
            findings.append({
                'finding_type': 'network',
                'severity': 'high' if sure else 'medium',
                'title': f"{title} from {_first(pattern['from'])}",
                'description': f"{pattern['title']}." + (
                    '' if similar is None else f' {similar:.0%} of these connections resemble recorded attacks.'),
                'confidence': 0.5 if similar is None else similar if sure else 1 - similar,
                'details': {'pattern': pattern},
                'remediation': advice,
            })
        names = answer.get('suspicious_dns') or []
        if names:
            findings.append({
                'finding_type': 'network',
                'severity': 'medium' if len(names) >= 3 else 'low',
                'title': '1 website name that looks made up' if len(names) == 1
                         else f'{len(names)} website names that look made up',
                'description': 'Harmful programs often make up long random names to find their server.',
                'details': {'suspicious_domains': names},
                'remediation': 'Check whether you know these names, and which device asked for them.',
            })
        return answer, findings, f"{answer['packet_count']:,} packets read."

    def _check_strings(self, data):
        strings = file_analyzer.read_text(data)
        note = f"{strings['total_strings']:,} pieces of text read."
        if not strings['suspicious_strings']:
            return strings, [], note
        # Web addresses are in nearly every file. Commands and registry paths say a little more.
        telling = bool(strings['commands'] or strings['registry_keys'])
        return strings, [{
            'finding_type': 'strings',
            'severity': 'low' if telling else 'info',
            'title': 'Commands or registry paths in the text' if telling else 'Addresses in the text',
            'description': 'Ordinary files contain these too. They help to understand what the file does.',
            'details': {'strings': strings},
            'remediation': 'Read the list and check that nothing in it surprises you.',
        }], note

    @staticmethod
    def _service(url) -> MLClient:
        if not url:
            raise CheckFailed('The analysis service is not set up.', can_retry=False)
        return MLClient(base_url=url)


def off_the_loop(work: Callable[[], Any]) -> Any:
    """Read a file without holding up the requests that the same process answers meanwhile.

    The web server runs everything in one thread and switches whenever something waits. Reading
    a file never waits, so it goes to a real thread of its own.
    """
    try:
        from gevent import get_hub, monkey
    except ImportError:
        return work()
    return get_hub().threadpool.apply(work) if monkey.is_module_patched('threading') else work()


def _what_matched(match: dict) -> str:
    about = (match['description'] or '').strip().rstrip('.')
    if not match['own']:
        return f"{about or 'The file matches this detection rule'}."
    # The name of a rule of one's own rarely says what it looks for, so the text it found is named.
    place = next(iter(match['matched_strings']), None)
    words = bytes.fromhex(place['data']).replace(b'\0', b'') if place else b''
    found = ''
    if words and all(32 <= letter < 127 for letter in words):
        found = f'It found "{words.decode()[:60]}" at byte {place["offset"]:,}. '
    return (f"{about + '. ' if about else ''}{found}This rule comes from the owner of the account, "
            'not from ThreatForge.')


def _first(addresses: list[str]) -> str:
    return addresses[0] if len(addresses) == 1 else f'{addresses[0]} and others' if addresses else 'an unknown address'


def tidy(value: Any, items: int = 100, letters: int = 1000) -> Any:
    """Make a result small enough to store, and free of values the database refuses."""
    if isinstance(value, dict):
        return {str(key): tidy(item, items, letters) for key, item in list(value.items())[:items]}
    if isinstance(value, (list, tuple)):
        return [tidy(item, items, letters) for item in value[:items]]
    if isinstance(value, str):
        return value.replace('\x00', '')[:letters]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value
