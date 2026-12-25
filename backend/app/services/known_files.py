"""Looks a file up in public lists. Only its checksum or its product name is sent, never the file.

Two lists are asked:
- CIRCL hashlookup knows billions of files: published software, and malware seen by researchers.
- The Windows package catalog (winget) names the official installers of about 17,000 products.
"""
import io
import json
import logging
import os
import re
import sqlite3
import tempfile
import time
import zipfile
import zlib
from typing import Any
from urllib.parse import quote

from . import public_lists
from .public_lists import ListUnavailable

logger = logging.getLogger('threatforge.known_files')

HASH_LIST = 'https://hashlookup.circl.lu/lookup/sha256/'
CATALOG = 'https://cdn.winget.microsoft.com/cache/'
HASH_LIST_NAME, CATALOG_NAME = 'CIRCL hashlookup', 'Windows package catalog'

KEEP_ANSWER_SECONDS, KEEP_CATALOG_SECONDS = 3600, 24 * 3600
LONGEST_SEARCH_SECONDS = 10
MOST_PACKAGES, MOST_VERSIONS = 3, 2
NEUTRAL_TRUST = 50
ABOUT_BYTES = 8192


def look_up(sha256: str, program: bytes | None = None) -> dict[str, Any]:
    """`malware` or `software` when a list knows the file, and the names of the lists that answered.

    Raises ListUnavailable when none of them answered.
    """
    answer: dict[str, Any] = {'asked': [], 'malware': None, 'software': None}
    if program is not None:
        about = about_program(program)
        answer['about'] = about
        try:
            answer['software'] = find_installer(sha256, about)
            answer['asked'].append(CATALOG_NAME)
        except ListUnavailable as problem:
            logger.info('The package catalog could not be used: %s', problem)
    try:
        listed = public_lists.remembered(f'hash {sha256}', KEEP_ANSWER_SECONDS, lambda: _ask_hash_list(sha256))
        answer['asked'].append(HASH_LIST_NAME)
        if listed:
            kind = 'malware' if listed.get('KnownMalicious') else 'software'
            answer[kind] = answer[kind] or _entry(listed)
    except ListUnavailable as problem:
        logger.info('The list of known files could not be used: %s', problem)
    if not answer['asked']:
        raise ListUnavailable('no list answered')
    return answer


# ── Known files ──────────────────────────────────────────────────────

def _ask_hash_list(sha256: str) -> dict | None:
    data = public_lists.fetch(HASH_LIST + sha256.lower(), 200_000)
    if data is None:
        return None
    try:
        answer = json.loads(data)
    except ValueError as error:
        raise ListUnavailable('not readable') from error
    if not isinstance(answer, dict) or str(answer.get('SHA-256', sha256)).lower() != sha256.lower():
        raise ListUnavailable('an answer about another file')
    return answer


def _entry(listed: dict) -> dict[str, Any]:
    # The list also names a product, but only the one in which a file was seen first.
    name = listed.get('PackageName') or listed.get('FileName') or ''
    trust = listed.get('hashlookup:trust')
    return {
        'list': HASH_LIST_NAME,
        'name': re.split(r'[\\/]', str(name).strip())[-1][:120] or None,
        'version': str(listed.get('PackageVersion') or '')[:40] or None,
        'reported_by': str(listed['KnownMalicious'])[:80] if listed.get('KnownMalicious') else None,
        'trust': trust if isinstance(trust, (int, float)) else NEUTRAL_TRUST,
        # Malware often brings ordinary libraries along, so the list names those as both.
        'published': bool(listed.get('RDS:package_id')) or str(listed.get('db', '')).startswith('nsrl'),
    }


# ── Official installers ──────────────────────────────────────────────

def about_program(data: bytes) -> dict[str, str]:
    """The name, maker and version that a program states about itself. Anyone can write anything there."""
    start = data.find('VS_VERSION_INFO'.encode('utf-16-le'))
    part = data[start:start + ABOUT_BYTES] if start >= 0 else b''
    about = {}
    for key in ('ProductName', 'CompanyName', 'ProductVersion', 'FileVersion'):
        name = key.encode('utf-16-le') + b'\0\0'
        at = part.find(name)
        if at < 0:
            continue
        text = part[at + len(name):]
        if text[:2] == b'\0\0':
            text = text[2:]
        value = text[:400].decode('utf-16-le', errors='replace').split('\0')[0].strip()
        if value:
            about[key] = value[:200]
    return about


def find_installer(sha256: str, about: dict[str, str]) -> dict[str, Any] | None:
    """The product whose official installer is exactly this file."""
    name = about.get('ProductName', '')
    short = re.sub(r'(?i)\b(setup|installer|install|x64|x86|64-bit|32-bit|v?\d+(\.\d+)+)\b', '', name)
    names = {_plain(name), _plain(short)} - {''}
    if not names:
        return None
    makers = {_plain(about.get('CompanyName', ''), legal=True)} - {''}
    versions = [about[key] for key in ('ProductVersion', 'FileVersion') if key in about]
    ends = time.monotonic() + LONGEST_SEARCH_SECONDS
    for package, title, checksum in _packages(names, makers):
        for version, address in _versions(package, checksum, versions):
            if time.monotonic() > ends:
                return None
            manifest = public_lists.remembered(
                f'manifest {address}', KEEP_CATALOG_SECONDS,
                lambda address=address: public_lists.fetch(CATALOG + quote(address), 2_000_000)) or b''
            if re.search(rb'Sha256:\s*[\'"]?' + sha256.encode(), manifest, re.IGNORECASE):
                return {'list': CATALOG_NAME, 'name': title, 'version': version, 'package': package,
                        'trust': 100}
    return None


def _plain(name: str, legal: bool = False) -> str:
    """The catalog stores names in small letters, without signs, spaces and forms of companies."""
    words = re.findall(r'[^\W_]+', name.lower())
    if legal:
        forms = {'inc', 'ltd', 'llc', 'gmbh', 'corp', 'corporation', 'co', 'company', 'limited', 'kft', 'ag', 'bv',
                 'sro', 'sa', 'srl', 'incorporated', 'as', 'ab', 'oy', 'pty', 'kg', 'plc'}
        words = [word for word in words if word not in forms] or words
    return ''.join(words)


def _packages(names: set[str], makers: set[str]) -> list[tuple[str, str, str]]:
    """The products with one of these names, those of the same maker first."""
    path = public_lists.remembered('catalog', KEEP_CATALOG_SECONDS, _load_catalog)
    try:
        with sqlite3.connect(f'file:{path}?mode=ro', uri=True) as catalog:
            rows = catalog.execute(
                'SELECT p.id, p.name, p.hash, group_concat(m.norm_publisher, " ") FROM norm_names2 n '
                'JOIN packages p ON p.rowid = n.package LEFT JOIN norm_publishers2 m ON m.package = p.rowid '
                f"WHERE n.norm_name IN ({','.join('?' * len(names))}) GROUP BY p.rowid LIMIT 200",
                tuple(names)).fetchall()
    except sqlite3.Error as error:
        raise ListUnavailable('the catalog has another form') from error
    rows.sort(key=lambda row: not makers & set((row[3] or '').split()))
    return [(package, title, bytes(checksum).hex()) for package, title, checksum, _ in rows[:MOST_PACKAGES] if checksum]


def _load_catalog() -> str:
    """Download the catalog and return where it is stored."""
    data = public_lists.fetch(CATALOG + 'source2.msix', 40_000_000)
    path = os.path.join(tempfile.gettempdir(), f'threatforge-catalog-{os.getpid()}.db')
    try:
        with zipfile.ZipFile(io.BytesIO(data or b'')) as package:
            entry = package.getinfo('Public/index.db')
            if entry.file_size > 100_000_000:
                raise ListUnavailable('the catalog is too large')
            with open(path + '.new', 'wb') as target:
                target.write(package.read(entry))
        os.replace(path + '.new', path)
    except (zipfile.BadZipFile, KeyError, OSError) as error:
        raise ListUnavailable('the catalog has another form') from error
    return path


def _versions(package: str, checksum: str, wanted: list[str]) -> list[tuple[str, str]]:
    """The versions to compare: the one that the file states, then the newest."""
    address = f'{CATALOG}packages/{quote(package)}/{checksum[:8]}/versionData.mszyml'
    data = public_lists.remembered(
        f'versions {address}', KEEP_CATALOG_SECONDS, lambda: public_lists.fetch(address, 5_000_000)) or b''
    listed = re.findall(r"- v: '?\"?([^'\"\n]+)'?\"?\s*\n(?:\s+(?!- ).*\n)*?\s+rP: (\S+)", _unpack(data) + '\n')
    same = [entry for entry in listed if any(_same_version(entry[0], version) for version in wanted)]
    return list(dict.fromkeys(same + listed[:1]))[:MOST_VERSIONS]


def _same_version(one: str, other: str) -> bool:
    """8.50 and 8.50.0.0 are the same version."""
    def parts(text):
        return [int(number) for number in re.findall(r'\d+', text)] or [-1]
    a, b = parts(one), parts(other)
    size = max(len(a), len(b))
    return a + [0] * (size - len(a)) == b + [0] * (size - len(b))


def _unpack(data: bytes) -> str:
    """Read the MSZIP format: blocks of deflated data, each building on the one before."""
    at, out = data.find(b'CK') - 4, b''
    try:
        while 0 <= at < len(data) - 6:
            size = int.from_bytes(data[at:at + 4], 'little')
            out += zlib.decompressobj(-15, zdict=out[-32768:]).decompress(data[at + 6:at + 4 + size], 1 << 16)
            at += 4 + max(size, 1)
    except zlib.error as error:
        raise ListUnavailable('the catalog has another form') from error
    return out.decode('utf-8', errors='replace')
