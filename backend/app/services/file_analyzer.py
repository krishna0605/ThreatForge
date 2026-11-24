"""Reads what a file is and what is in it. Files are never run."""
import hashlib
import math
import re
from collections import Counter
from functools import lru_cache
from typing import Any

try:
    import yara
except ImportError:
    yara = None

# Numbers in the shape of an address that programs carry for other reasons: "2.5.4.3" stands for
# a name in a certificate, and "6.0.0.0" is a version.
NOT_AN_ADDRESS = re.compile(r'2\.5\.(?:4|8|29)\.\d+|1\.3\.(?:6|14|36|101|132)\.\d+|\d+\.\d+\.0\.0')

SHORTEST_TEXT = 6
PART_SIZE = 1 << 20
LONGEST_PIECE = 8192
# Windows stores text with a zero after every letter.
TEXT = re.compile(rb'(?:[\x20-\x7e]\x00){%d,}|[\x20-\x7e]{%d,}' % (SHORTEST_TEXT, SHORTEST_TEXT))
NO_TEXT = re.compile(rb'[^\x20-\x7e]{2}')  # never inside a piece of text, narrow or wide

_PART = r'(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)'
WEB_ADDRESS = re.compile(r'https?://[\w\-._~:/?#\[\]@!$&\'()*+,;=%]{1,2000}', re.IGNORECASE)
# version="5.1.0.0" has the shape of an address, but is none
IP_ADDRESS = re.compile(rf'(version\W{{0,4}})?(?<![\w.])((?:{_PART}\.){{3}}{_PART})(?![\w]|\.\d)', re.IGNORECASE)
# The limits keep the time short on files that are made to slow a search down.
EMAIL = re.compile(r'(?<![\w.+-])[\w.+-]{1,64}@[\w-]{1,63}\.[\w.]{1,190}')
REGISTRY_PATH = re.compile(r'HKEY_[\w\\]+', re.IGNORECASE)
PACKED_TEXT = re.compile(r'[A-Za-z0-9+/]{40,}')
COMMANDS = ('cmd.exe', 'powershell', 'wscript', 'cscript', 'mshta', 'rundll32', 'regsvr32', 'certutil')
MOST = {'suspicious_strings': 50, 'urls': 20, 'ips': 20, 'emails': 10, 'registry_keys': 10, 'commands': 10}


@lru_cache(maxsize=1)
def _entropy_rule():
    """YARA counts bytes a hundred times faster than Python does."""
    return yara.compile(source='import "console" import "math" '
                               'rule entropy { condition: console.log(math.entropy(0, filesize)) }')


def entropy_of(data: bytes) -> float:
    """How evenly the byte values are spread, from 0 to 8."""
    if not data:
        return 0.0
    if yara and len(data) > 4096:
        told: list[str] = []
        _entropy_rule().match(data=data, console_callback=told.append)
        if told:
            return round(float(told[0]), 4)
    return round(-sum(count / len(data) * math.log2(count / len(data)) for count in Counter(data).values()), 4) + 0.0


@lru_cache(maxsize=2)
def _magic(mime: bool):
    import magic
    return magic.Magic(mime=mime)


def describe(data: bytes) -> dict[str, Any]:
    """Size, fingerprint and type."""
    about = {'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
    try:
        return {
            **about,
            'mime_type': _magic(True).from_buffer(data), 'magic_description': _magic(False).from_buffer(data),
        }
    except Exception:  # the library is missing, or stumbles over this file
        return {**about, 'mime_type': 'application/octet-stream', 'magic_description': None}


def read_program(data: bytes) -> dict[str, Any]:
    """Sections and borrowed functions of a Windows program. Nothing else is read, because large
    programs carry tens of thousands of other entries that no check uses."""
    import pefile

    imports = pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_IMPORT']
    dotnet = pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_COM_DESCRIPTOR']
    try:
        pe = pefile.PE(data=data, fast_load=True)
        pe.parse_data_directories([imports])
    except pefile.PEFormatError:
        return {'is_pe': False, 'sections': [], 'imports': []}
    return {
        'is_pe': True,
        'dotnet': any(entry.VirtualAddress for entry in pe.OPTIONAL_HEADER.DATA_DIRECTORY[dotnet:dotnet + 1]),
        'sections': [{
            'name': section.Name.decode('utf-8', errors='replace').strip('\x00'),
            'virtual_size': section.Misc_VirtualSize,
            'raw_size': section.SizeOfRawData,
            'entropy': entropy_of(section.get_data()),
            'executable': bool(section.Characteristics & 0x20000000),
        } for section in pe.sections],
        'imports': [{
            'dll': library.dll.decode('utf-8', errors='replace'),
            'functions': [
                function.name.decode('utf-8', errors='replace') for function in library.imports if function.name],
        } for library in getattr(pe, 'DIRECTORY_ENTRY_IMPORT', [])],
        'entry_point': hex(pe.OPTIONAL_HEADER.AddressOfEntryPoint),
        'image_base': hex(pe.OPTIONAL_HEADER.ImageBase),
        'number_of_sections': len(pe.sections),
    }


def _parts(data: bytes):
    """The file in parts that never cut a piece of text in two.

    A search keeps every other task of the process waiting until it returns, so one search over
    a large file would hold up the website.
    """
    start = 0
    while start < len(data):
        cut = NO_TEXT.search(data, start + PART_SIZE)
        end = cut.start() + 1 if cut else len(data)
        yield data[start:end]
        start = end


def _pieces(data: bytes):
    """Every piece of text in the order of the file. Very long ones come in parts, cut at a space."""
    for part in _parts(data):
        # The same text often appears many times in a row.
        for piece, times in Counter(TEXT.findall(part)).items():
            text = (piece[::2] if piece[1] == 0 else piece).decode('ascii')
            if len(text) <= LONGEST_PIECE:
                yield text, times
                continue
            start = 0
            while start < len(text):
                end = text.find(' ', start + LONGEST_PIECE, start + LONGEST_PIECE + 2000)
                end = end if end > 0 else start + LONGEST_PIECE
                yield text[start:end], times if start == 0 else 0
                start = end


def read_text(data: bytes) -> dict[str, Any]:
    """How many pieces of text are in a file, and the ones that say something about what it does."""
    total = 0
    found: dict[str, dict[str, None]] = {name: {} for name in MOST}
    for text, times in _pieces(data):
        total += times
        low = text.lower()
        urls = WEB_ADDRESS.findall(text) if '://' in text else []
        addresses = [address for version, address in IP_ADDRESS.findall(text)
                     if not version and (urls or not NOT_AN_ADDRESS.fullmatch(address))] if text.count('.') >= 3 else []
        here = {
            'urls': urls,
            'ips': addresses,
            'emails': EMAIL.findall(text) if '@' in text else [],
            'registry_keys': REGISTRY_PATH.findall(text) if 'hkey_' in low else [],
            'commands': [command for command in COMMANDS if command in low],
        }
        for name, values in here.items():
            if values and len(found[name]) < MOST[name]:
                found[name].update(dict.fromkeys(values))
        if len(found['suspicious_strings']) < MOST['suspicious_strings'] and (
                any(here.values()) or (len(text) >= 40 and PACKED_TEXT.search(text))):
            found['suspicious_strings'][text[:200]] = None
    return {'total_strings': total, **{name: list(values)[:MOST[name]] for name, values in found.items()}}
