"""What the scanner reads from a file."""
import hashlib
import random
import time

import pefile
import pytest

from app.services import file_analyzer
from app.services.file_analyzer import describe, entropy_of, read_program, read_text
from tests.windows_program import program


@pytest.mark.parametrize('data,expected', [
    (b'', 0), (bytes(1000), 0), (bytes(9000), 0), (bytes(range(256)), 8), (b'\x00\xff' * 500, 1), (b'\x00\xff' * 5000, 1),
])
def test_entropy(data, expected):
    assert entropy_of(data) == expected


def test_both_ways_to_count_give_the_same_entropy(monkeypatch):
    data = random.Random(1).randbytes(6000) + bytes(5000)
    fast = entropy_of(data)
    monkeypatch.setattr(file_analyzer, 'yara', None)
    assert fast == pytest.approx(entropy_of(data), abs=0.0002)


def test_describe():
    about = describe(b'Hello, ThreatForge!')
    assert (about['size'], about['sha256']) == (19, hashlib.sha256(b'Hello, ThreatForge!').hexdigest())
    assert about['mime_type']


def test_describe_without_the_type_library(monkeypatch):
    def missing(_):
        raise ImportError('failed to find libmagic')
    monkeypatch.setattr(file_analyzer, '_magic', missing)
    assert describe(b'x')['mime_type'] == 'application/octet-stream'


def test_read_program():
    found = read_program(program(imports={'KERNEL32.dll': ['CreateFileW', 'WriteFile'], 'USER32.dll': ['MessageBoxW']}))
    assert found['is_pe'] and found['number_of_sections'] == len(found['sections'])
    assert found['imports'] == [
        {'dll': 'KERNEL32.dll', 'functions': ['CreateFileW', 'WriteFile']}, {'dll': 'USER32.dll', 'functions': ['MessageBoxW']}]
    assert found['dotnet'] is False
    code = found['sections'][0]
    assert (code['name'], code['executable']) == ('.text', True)


def test_only_the_parts_that_are_used_are_read(monkeypatch):
    asked = []
    reading = pefile.PE.parse_data_directories
    monkeypatch.setattr(pefile.PE, 'parse_data_directories', lambda self, wanted=None, *rest: asked.append(wanted) or reading(self, wanted, *rest))
    read_program(program())
    assert asked == [[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_IMPORT']]]


@pytest.mark.parametrize('data', [b'This is not a program', b'MZ' + bytes(200)])
def test_not_a_program(data):
    assert read_program(data) == {'is_pe': False, 'sections': [], 'imports': []}


class TestReadText:
    def test_finds_text(self):
        assert read_text(b'\x00\x00This is a test string\x00\x00')['total_strings'] == 1

    def test_finds_addresses(self):
        found = read_text(b'\x00\x00https://some-domain.test/file\x00\x00')
        assert found['urls'] == ['https://some-domain.test/file']
        assert found['suspicious_strings'] == ['https://some-domain.test/file']

    def test_finds_commands(self):
        data = b'\x00run PowerShell -nop\x00\x00then powershell again\x00' + 'cmd.exe /c dir'.encode('utf-16-le')
        assert read_text(data)['commands'] == ['powershell', 'cmd.exe']

    def test_tells_addresses_from_version_numbers(self):
        data = b'version="5.1.0.0"\x00server 10.0.0.7 answered\x00build 1.2.3.4.5\x00host 300.1.1.1\x00'
        assert read_text(data)['ips'] == ['10.0.0.7']

    def test_skips_numbers_that_are_no_addresses(self):
        data = b'2.5.4.3\x002.5.29.17\x001.3.6.1\x001.3.14.3\x006.0.0.0\x00http://2.5.4.3/setup\x009.9.9.9\x00'
        assert read_text(data)['ips'] == ['2.5.4.3', '9.9.9.9']
        assert read_text(data.replace(b'http://', b''))['ips'] == ['9.9.9.9']

    def test_gives_the_same_order_every_time(self):
        data = b'\x00'.join(b'http://site-%d.test' % number for number in range(9))
        assert read_text(data)['urls'] == [f'http://site-{number}.test' for number in range(9)]

    def test_text_is_never_cut_in_two(self, monkeypatch):
        chance = random.Random(3)
        data = b''.join(
            chance.randbytes(chance.randint(0, 40)) + (b'narrow text %d' % at if at % 2 else f'wide text {at}'.encode('utf-16-le')) + b'\0\x01'
            for at in range(400))
        whole = read_text(data)
        for size in (1, 7, 64, 1000):
            monkeypatch.setattr(file_analyzer, 'PART_SIZE', size)
            assert read_text(data) == whole
        assert whole['total_strings'] > 400

    @pytest.mark.parametrize('data', [
        b'a' * 3_000_000 + b'@', b'a@' * 1_500_000, b'a.' * 1_500_000 + b'@b', b'1.' * 1_500_000, b'http://' * 400_000,
        b'A\0' * 1_500_000, bytes(3_000_000), b'\xff' * 3_000_000, b'version ' * 300_000 + b'...', b'word @ ... :// ' * 200_000,
    ], ids=lambda data: str(data[:12]))
    def test_no_file_can_slow_it_down(self, data):
        started = time.perf_counter()
        read_text(data)
        assert time.perf_counter() - started < 4

    def test_an_empty_file(self):
        found = read_text(b'')
        assert found['total_strings'] == 0 and found['suspicious_strings'] == []
