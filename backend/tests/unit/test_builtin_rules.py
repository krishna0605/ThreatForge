"""The rules that ship with the app can be read, and match only what they describe.

Everything is matched in memory. Written to disk, some of these samples would alarm a virus scanner.
"""
from pathlib import Path

import pytest

yara = pytest.importorskip('yara')

FOLDER = Path(__file__).parents[2] / 'yara_rules'
FILES = sorted(FOLDER.rglob('*.yar'))
PROGRAM, ARCHIVE, CAPTURE = b'MZ' + b'\x00' * 200, b'PK\x03\x04' + b'\x00' * 26, b'\xd4\xc3\xb2\xa1' + b'\x00' * 20


def matches(data):
    found = set()
    for file in FILES:
        found |= {match.rule for match in yara.compile(str(file)).match(data=data)}
    return found


@pytest.mark.parametrize("file", FILES, ids=lambda file: file.stem)
def test_every_rule_can_be_read_and_explains_itself(file):
    for rule in yara.compile(source=file.read_text(encoding='utf-8'), includes=False):
        assert rule.meta['severity'] in ('low', 'medium', 'high', 'critical')
        assert rule.meta['description'] and rule.meta['category'] == file.parent.name


@pytest.mark.parametrize("data,rule", [
    (PROGRAM + b'UPX0\x00\x00UPX1' + b'\x00' * 500 + b'UPX!', 'known_packer_upx'),
    (PROGRAM + b'.MPRESS1', 'suspicious_packer'),
    (PROGRAM + b'CreateRemoteThread\x00VirtualAllocEx\x00WriteProcessMemory\x00cmd.exe /c dir', 'suspicious_strings'),
    (PROGRAM + 'Your important files are encrypted'.encode('utf-16-le') + b' Bitcoin', 'ransomware_indicators'),
    (PROGRAM + b'URLDownloadToFileW\x00GetTempPathW\x00CreateProcessW', 'trojan_dropper'),
    (PROGRAM + b'SetWindowsHookExW\x00keylog.txt', 'keylogger_indicators'),
    (CAPTURE + b'POST /data/gate.php HTTP/1.1', 'network_c2_beacon'),
    (b'http://' + b'a2' * 28 + b'.onion/', 'network_suspicious_urls'),
    (CAPTURE + b'USER me\r\nPASS secret\r\nSTOR file.zip\r\n', 'network_ftp_upload'),
    (ARCHIVE + b'invoice.pdf.exe', 'suspicious_double_extension'),
    (b'X5O!P%@AP' + b'[...]' + b'-STANDARD-ANTIVIRUS-TEST-' + b'[...]\r\n', 'antivirus_test_file'),
])
def test_what_each_rule_finds(data, rule):
    assert matches(data) == {rule}


@pytest.mark.parametrize("data", [
    PROGRAM + b'MPRESS is a packer. UPX! aPlib',
    PROGRAM + b'GetKeyState\x00GetKeyboardState\x00GetClipboardData\x00SetWindowsHookExW',
    PROGRAM + b'cmd.exe\x00powershell\x00ShellExecuteW\x00InternetOpenW\x00HttpSendRequestW\x00%TEMP%',
    b'Read more at https://bit.ly/abc and https://example.xyz/ or raw.githubusercontent.com',
    b'Content-Length: 512\r\n\r\n' + b'QUJD' * 100,
    b'The STOR command uploads a file. Our guide covers invoice.pdf.exe tricks.',
    ARCHIVE + b'report.pdf notes.txt setup.exe',
    b'The test file begins with X5O!P%@AP and contains -STANDARD-ANTIVIRUS-TEST-.',
])
def test_ordinary_files_match_nothing(data):
    assert matches(data) == set()
