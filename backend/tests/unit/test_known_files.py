"""Looking files up in public lists, with made-up lists."""
import io
import json
import sqlite3
import zipfile
import zlib
from types import SimpleNamespace

import pytest

from app.services import known_files, public_lists
from app.services.public_lists import ListUnavailable

FILE, OTHER = 'ab' * 32, 'cd' * 32
SEVEN = {'ProductName': '7-Zip Installer', 'CompanyName': 'Igor Pavlov Ltd.', 'ProductVersion': '26.06.0.0'}


def words(**about) -> bytes:
    """The part of a program in which it names itself."""
    return b'MZ....' + 'VS_VERSION_INFO'.encode('utf-16-le') + b''.join(
        (key + '\0').encode('utf-16-le') + b'\0\0' + (value + '\0').encode('utf-16-le') for key, value in about.items())


def mszip(text: str) -> bytes:
    out, before = b'header, 28 bytes long.......', b''
    for start in range(0, len(text), 32768):
        part = text.encode()[start:start + 32768]
        packer = zlib.compressobj(wbits=-15, **({'zdict': before} if before else {}))
        block = b'CK' + packer.compress(part) + packer.flush()
        out, before = out + len(block).to_bytes(4, 'little') + block, part
    return out


def catalog(tmp_path) -> bytes:
    path = tmp_path / 'index.db'
    with sqlite3.connect(path) as database:
        database.executescript('CREATE TABLE packages(id, name, moniker, latest_version, hash);'
                               'CREATE TABLE norm_names2(norm_name, package); CREATE TABLE norm_publishers2(norm_publisher, package);')
        for number, (package, name, maker) in enumerate((
                ('Someone.7zip', '7-Zip copy', 'someone'), ('7zip.7zip', '7-Zip', 'igorpavlov')), 1):
            database.execute('INSERT INTO packages(rowid, id, name, hash) VALUES (?, ?, ?, ?)', (number, package, name, bytes([number]) * 32))
            database.execute('INSERT INTO norm_names2 VALUES (?, ?)', ('7zip', number))
            database.execute('INSERT INTO norm_publishers2 VALUES (?, ?)', (maker, number))
    database.close()
    file = io.BytesIO()
    with zipfile.ZipFile(file, 'w') as package:
        package.write(path, 'Public/index.db')
    return file.getvalue()


@pytest.fixture
def lists(tmp_path, monkeypatch):
    """Public lists that answer from a dictionary, and remember what they were asked."""
    monkeypatch.setattr(known_files.tempfile, 'gettempdir', lambda: str(tmp_path))
    versions = ''.join(f'- v: {version}\n  rP: manifests/7/{version}\n  s256H: 00\n' for version in ('27.00', '26.06', '26.05'))
    pages = {
        known_files.CATALOG + 'source2.msix': catalog(tmp_path),
        known_files.CATALOG + 'packages/7zip.7zip/02020202/versionData.mszyml': mszip('sV: 1.0\nvD:\n' + versions + '# ' + 'x' * 40_000),
        known_files.CATALOG + 'manifests/7/26.06': f'Installers:\n- InstallerSha256: {FILE.upper()}\n'.encode(),
    }
    asked = []

    def fetch(address, limit):
        asked.append(address)
        page = pages.get(address)
        if isinstance(page, Exception):
            raise page
        return page
    monkeypatch.setattr(public_lists, 'fetch', fetch)
    public_lists.forget_all()
    yield SimpleNamespace(pages=pages, asked=asked)
    public_lists.forget_all()


def test_reads_what_a_program_says_about_itself():
    assert known_files.about_program(words(**SEVEN)) == SEVEN
    assert known_files.about_program(b'MZ' + bytes(500)) == {}


def test_finds_the_official_installer(lists):
    found = known_files.look_up(FILE, words(**SEVEN))
    assert found['software'] == {
        'list': 'Windows package catalog', 'name': '7-Zip', 'version': '26.06', 'package': '7zip.7zip', 'trust': 100}
    assert found['malware'] is None
    known_files.look_up(FILE, words(**SEVEN))
    assert len(lists.asked) == len(set(lists.asked)), 'each page is asked for once a day'


def test_a_copy_under_a_known_name_is_not_the_official_file(lists):
    assert known_files.look_up(OTHER, words(**SEVEN))['software'] is None


def test_the_file_never_leaves(lists):
    known_files.look_up(FILE, words(**SEVEN, FileVersion='1'))
    assert all(address.startswith(('https://cdn.winget.microsoft.com/', 'https://hashlookup.circl.lu/lookup/sha256/' + FILE))
               for address in lists.asked)


def test_known_malware_and_known_software(lists):
    answer = {'SHA-256': FILE.upper(), 'FileName': './usr/bin/tool.exe', 'hashlookup:trust': 30}
    lists.pages[known_files.HASH_LIST + FILE] = json.dumps({**answer, 'KnownMalicious': 'malshare.com'}).encode()
    malware = known_files.look_up(FILE)['malware']
    assert (malware['name'], malware['reported_by'], malware['published']) == ('tool.exe', 'malshare.com', False)

    public_lists.forget_all()
    lists.pages[known_files.HASH_LIST + FILE] = json.dumps({**answer, 'KnownMalicious': 'malshare.com', 'db': 'nsrl_legacy'}).encode()
    assert known_files.look_up(FILE)['malware']['published'] is True

    public_lists.forget_all()
    lists.pages[known_files.HASH_LIST + FILE] = json.dumps(answer).encode()
    found = known_files.look_up(FILE)
    assert (found['malware'], found['software']['name']) == (None, 'tool.exe')


@pytest.mark.parametrize('page', [b'<html>', b'[]', json.dumps({'SHA-256': OTHER}).encode(), ListUnavailable('silent')])
def test_a_list_that_cannot_be_used(lists, page):
    lists.pages[known_files.HASH_LIST + FILE] = page
    with pytest.raises(ListUnavailable):
        known_files.look_up(FILE)
    # The other list still answers.
    assert known_files.look_up(FILE, words(**SEVEN))['asked'] == ['Windows package catalog']


@pytest.mark.parametrize('page', [None, b'no archive', ListUnavailable('silent')])
def test_a_catalog_that_cannot_be_used(lists, page):
    lists.pages[known_files.CATALOG + 'source2.msix'] = page
    assert known_files.look_up(FILE, words(**SEVEN))['asked'] == ['CIRCL hashlookup']


def test_versions_are_compared_as_numbers():
    assert known_files._same_version('8.50', '8.50.0.0') and not known_files._same_version('8.5', '8.50')


# ── Downloads ────────────────────────────────────────────────────────

@pytest.mark.parametrize('address', [
    'http://127.0.0.1/list', 'http://localhost/list', 'http://10.0.0.8/', 'http://169.254.169.254/latest/meta-data',
    'http://[::1]/', 'file:///etc/passwd', 'ftp://example.com/', 'http:///nothing',
])
def test_an_address_never_leads_into_the_own_network(address, monkeypatch):
    monkeypatch.setattr(public_lists.requests, 'get', lambda *a, **k: pytest.fail('asked'))
    with pytest.raises(ListUnavailable):
        public_lists.fetch(address, 100)


@pytest.mark.parametrize('status,body,result', [
    (200, b'x' * 100, b'x' * 100), (404, b'', None), (200, b'x' * 101, ListUnavailable), (500, b'', ListUnavailable),
    (302, b'', ListUnavailable),
])
def test_limits_of_a_download(status, body, result, monkeypatch):
    class Answer:
        status_code = status
        iter_content = staticmethod(lambda size: iter([body]))
        __enter__ = lambda self: self
        __exit__ = lambda self, *error: None
    monkeypatch.setattr(public_lists, '_is_public', lambda host: True)
    monkeypatch.setattr(public_lists.requests, 'get', lambda *a, **k: Answer())
    if result is ListUnavailable:
        with pytest.raises(ListUnavailable):
            public_lists.fetch('https://list.example/', 100)
    else:
        assert public_lists.fetch('https://list.example/', 100) == result


def test_answers_are_kept_for_a_while(monkeypatch):
    public_lists.forget_all()
    clock, asked = [0.0], []
    monkeypatch.setattr(public_lists.time, 'monotonic', lambda: clock[0])
    for at in (0, 9, 11):
        clock[0] = at
        public_lists.remembered('a', 10, lambda: asked.append(at))
    assert asked == [0, 11]
    for number in range(400):
        public_lists.remembered(str(number), 10, lambda: None)
    assert len(public_lists._kept) == public_lists.MOST_KEPT
    public_lists.forget_all()
