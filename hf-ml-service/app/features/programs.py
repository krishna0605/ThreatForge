"""Turns a Windows program into the numbers that the program model looks at.

`read_program` describes a file, `to_vector` turns that description into numbers. The records of
the EMBER 2018 data set have the same shape, so training and scanning share `to_vector`.
Nothing in the file is ever run.
"""
import struct
from typing import Any, Iterator
from zlib import crc32

import numpy as np

FEATURE_SET = 'programs-1'

# Values that a damaged or hostile file may claim are cut off here.
MOST_SECTIONS = 96
MOST_LIBRARIES = 512
MOST_FUNCTIONS = 20_000
LONGEST_NAME = 200

HALF_WINDOW = 1024
PIECE = 4 * 1024 * 1024

MACHINES = {0x14C: 'I386', 0x8664: 'AMD64', 0x1C0: 'ARM', 0x1C4: 'ARMNT', 0xAA64: 'ARM64'}
SUBSYSTEMS = {1: 'NATIVE', 2: 'WINDOWS_GUI', 3: 'WINDOWS_CUI', 10: 'EFI_APPLICATION', 11: 'EFI_BOOT_SERVICE_DRIVER'}
FILE_FLAGS = {
    0x0001: 'RELOCS_STRIPPED', 0x0004: 'LINE_NUMS_STRIPPED', 0x0008: 'LOCAL_SYMS_STRIPPED',
    0x0020: 'LARGE_ADDRESS_AWARE', 0x0100: 'CHARA_32BIT_MACHINE', 0x0200: 'DEBUG_STRIPPED',
    0x0400: 'REMOVABLE_RUN_FROM_SWAP', 0x0800: 'NET_RUN_FROM_SWAP', 0x1000: 'SYSTEM', 0x2000: 'DLL',
}
DLL_FLAGS = {
    0x0020: 'HIGH_ENTROPY_VA', 0x0040: 'DYNAMIC_BASE', 0x0080: 'FORCE_INTEGRITY', 0x0100: 'NX_COMPAT',
    0x0200: 'NO_ISOLATION', 0x0400: 'NO_SEH', 0x0800: 'NO_BIND', 0x2000: 'WDM_DRIVER', 0x4000: 'GUARD_CF',
    0x8000: 'TERMINAL_SERVER_AWARE',
}
SECTION_FLAGS = {
    0x00000020: 'CNT_CODE', 0x00000040: 'CNT_INITIALIZED_DATA', 0x00000080: 'CNT_UNINITIALIZED_DATA',
    0x02000000: 'MEM_DISCARDABLE', 0x10000000: 'MEM_SHARED', 0x20000000: 'MEM_EXECUTE',
    0x40000000: 'MEM_READ', 0x80000000: 'MEM_WRITE',
}
DIRECTORIES = (
    'EXPORT_TABLE', 'IMPORT_TABLE', 'RESOURCE_TABLE', 'EXCEPTION_TABLE', 'CERTIFICATE_TABLE',
    'BASE_RELOCATION_TABLE', 'DEBUG', 'ARCHITECTURE', 'GLOBAL_PTR', 'TLS_TABLE', 'LOAD_CONFIG_TABLE',
    'BOUND_IMPORT', 'IAT', 'DELAY_IMPORT_DESCRIPTOR', 'CLR_RUNTIME_HEADER',
)


# ── Reading a file ───────────────────────────────────────────────────

def entropy_of(counts: np.ndarray) -> float:
    """Shannon entropy in bits."""
    total = counts.sum()
    if not total:
        return 0.0
    share = counts[counts > 0] / total
    return float(-(share * np.log2(share)).sum())


def read_program(data: bytes) -> dict[str, Any] | None:
    """Describe a Windows program. None when the file is not one."""
    header = _header(data)
    if header is None:
        return None
    values = np.frombuffer(data, dtype=np.uint8)
    sections = _sections(data, values, header)
    imports = _imports(data, header, sections)
    return {
        'histogram': np.bincount(values, minlength=256),
        'byteentropy': _byte_entropy(values),
        'strings': _strings(data, values),
        'general': {'size': len(data), 'exports': _export_count(data, header, sections)},
        'header': {'coff': header['coff'], 'optional': header['optional']},
        'section': {'sections': sections},
        'imports': imports,
        'datadirectories': header['directories'],
    }


def _header(data: bytes) -> dict[str, Any] | None:
    if len(data) < 64 or data[:2] != b'MZ':
        return None
    start = struct.unpack_from('<I', data, 60)[0]
    if data[start:start + 4] != b'PE\0\0' or len(data) < start + 24 + 96:
        return None
    machine, count, _, _, _, size, flags = struct.unpack_from('<HHIIIHH', data, start + 4)
    at = start + 24
    magic = struct.unpack_from('<H', data, at)[0]
    wide = magic == 0x20B
    if not wide and magic != 0x10B:
        return None
    commit, tables = (96, 112) if wide else (84, 96)
    if len(data) < at + tables:
        return None

    directories = []
    announced = struct.unpack_from('<I', data, at + tables - 4)[0]
    for index, name in enumerate(DIRECTORIES):
        address, length = 0, 0
        if index < announced and at + tables + 8 * index + 8 <= len(data):
            address, length = struct.unpack_from('<II', data, at + tables + 8 * index)
        directories.append({'name': name, 'size': length, 'virtual_address': address})

    versions = struct.unpack_from('<6H', data, at + 40)
    subsystem, dll_flags = struct.unpack_from('<HH', data, at + 68)
    return {
        'wide': wide,
        'table': at + size,
        'count': min(count, MOST_SECTIONS),
        'directories': directories,
        'coff': {'machine': MACHINES.get(machine, ''), 'characteristics': _flags(flags, FILE_FLAGS)},
        'optional': {
            'subsystem': SUBSYSTEMS.get(subsystem, ''),
            'dll_characteristics': _flags(dll_flags, DLL_FLAGS),
            'magic': 'PE32_PLUS' if wide else 'PE32',
            'major_linker_version': data[at + 2],
            'minor_linker_version': data[at + 3],
            'major_operating_system_version': versions[0],
            'minor_operating_system_version': versions[1],
            'major_image_version': versions[2],
            'minor_image_version': versions[3],
            'major_subsystem_version': versions[4],
            'minor_subsystem_version': versions[5],
            'sizeof_code': struct.unpack_from('<I', data, at + 4)[0],
            'sizeof_headers': struct.unpack_from('<I', data, at + 60)[0],
            'sizeof_heap_commit': struct.unpack_from('<Q' if wide else '<I', data, at + commit)[0],
        },
    }


def _flags(value: int, names: dict[int, str]) -> list[str]:
    return [name for bit, name in names.items() if value & bit]


def _text(raw: bytes) -> str:
    return raw.split(b'\0', 1)[0][:LONGEST_NAME].decode('utf-8', 'replace')


def _sections(data: bytes, values: np.ndarray, header: dict) -> list[dict[str, Any]]:
    sections = []
    for index in range(header['count']):
        at = header['table'] + 40 * index
        if at + 40 > len(data):
            break
        name, vsize, address, size, offset = struct.unpack_from('<8sIIII', data, at)
        flags = struct.unpack_from('<I', data, at + 36)[0]
        sections.append({
            'name': _text(name),
            'size': size,
            'vsize': vsize,
            'address': address,
            'offset': offset,
            # Without the padding at the end of a section.
            'entropy': entropy_of(np.bincount(values[offset:offset + (min(size, vsize) or size)], minlength=256)),
            'props': _flags(flags, SECTION_FLAGS),
        })
    return sections


def _place(address: int, sections: list[dict]) -> int | None:
    """Where in the file something lies that Windows would load at this address."""
    for section in sections:
        if section['address'] <= address < section['address'] + max(section['vsize'], section['size']):
            return address - section['address'] + section['offset']
    return address if sections and address < min(s['address'] for s in sections) else None


def _name_at(data: bytes, address: int, sections: list[dict], skip: int = 0) -> str:
    place = _place(address, sections)
    if place is None:
        return ''
    return _text(data[place + skip:place + skip + LONGEST_NAME + 1])


def _imports(data: bytes, header: dict, sections: list[dict]) -> dict[str, list[str]]:
    """The libraries a program asks for, and the functions it takes from each."""
    found: dict[str, list[str]] = {}
    table = header['directories'][1]
    at = _place(table['virtual_address'], sections) if table['virtual_address'] else None
    left = MOST_FUNCTIONS
    for _ in range(MOST_LIBRARIES if at is not None else 0):
        if at + 20 > len(data):
            break
        lookup, _, _, name, bound = struct.unpack_from('<5I', data, at)
        at += 20
        if not name or not bound:
            break
        library = found.setdefault(_name_at(data, name, sections), [])
        for function in _functions(data, lookup or bound, header['wide'], sections, left):
            library.append(function)
            left -= 1
    return found


def _functions(data: bytes, address: int, wide: bool, sections: list[dict], left: int) -> Iterator[str]:
    at = _place(address, sections)
    if at is None or left <= 0:
        return
    size = 8 if wide else 4
    entries = np.frombuffer(data, dtype=f'<u{size}', count=min(left, max(len(data) - at, 0) // size), offset=at) \
        if len(data) - at >= size else ()
    by_number = 1 << (size * 8 - 1)
    for entry in map(int, entries):
        if not entry:
            return
        yield f'ordinal{entry & 0xFFFF}' if entry & by_number else _name_at(data, entry & 0x7FFFFFFF, sections, 2)


def _export_count(data: bytes, header: dict, sections: list[dict]) -> int:
    table = header['directories'][0]
    at = _place(table['virtual_address'], sections) if table['virtual_address'] else None
    if at is None or at + 40 > len(data):
        return 0
    return min(struct.unpack_from('<I', data, at + 20)[0], 65536)


def _byte_entropy(values: np.ndarray) -> np.ndarray:
    """How random each stretch of 2,048 bytes is, counted together with its byte values."""
    result = np.zeros((16, 16), dtype=np.int64)
    if len(values) < 2 * HALF_WINDOW:
        windows = np.bincount(values >> 4, minlength=16)[None, :]
    else:
        halves = len(values) // HALF_WINDOW
        rows = np.arange(halves, dtype=np.int64)[:, None] * 16
        pieces = [np.zeros((0, 16), dtype=np.int64)]
        step = PIECE // HALF_WINDOW
        for first in range(0, halves, step):
            last = min(first + step, halves)
            block = values[first * HALF_WINDOW:last * HALF_WINDOW].reshape(-1, HALF_WINDOW) >> 4
            numbered = (block + (rows[first:last] - first * 16)).ravel()
            pieces.append(np.bincount(numbered, minlength=(last - first) * 16).reshape(-1, 16))
        counts = np.concatenate(pieces)
        windows = counts[:-1] + counts[1:]
    share = windows / (2 * HALF_WINDOW)
    bits = -(share * np.log2(share, out=np.zeros_like(share), where=share > 0)).sum(axis=1) * 2
    np.add.at(result, np.minimum((bits * 2).astype(int), 15), windows)
    return result.ravel()


def _strings(data: bytes, values: np.ndarray) -> dict[str, Any]:
    """Counts readable text: runs of five or more printable characters."""
    counts = np.zeros(96, dtype=np.int64)
    runs, longest = 0, 0
    readable = np.zeros(len(values) + 2, dtype=np.int8)
    readable[1:-1] = (values >= 0x20) & (values <= 0x7F)
    change = np.diff(readable)
    starts, ends = np.flatnonzero(change == 1), np.flatnonzero(change == -1)
    long_enough = ends - starts >= 5
    starts, ends = starts[long_enough], ends[long_enough]
    runs = len(starts)
    longest = int((ends - starts).sum())
    if runs:
        inside = np.zeros(len(values) + 1, dtype=np.int8)
        inside[starts], inside[ends] = 1, -1
        chosen = values[np.cumsum(inside[:-1], dtype=np.int8).astype(bool)]
        counts = np.bincount(chosen - 0x20, minlength=96)
    small = data.lower()
    return {
        'numstrings': runs,
        'avlength': longest / runs if runs else 0,
        'printabledist': counts,
        'printables': longest,
        'entropy': entropy_of(counts),
        'paths': small.count(b'c:\\'),
        'urls': small.count(b'http://') + small.count(b'https://'),
        'registry': data.count(b'HKEY_'),
        'MZ': data.count(b'MZ'),
    }


# ── From a description to numbers ────────────────────────────────────

SECTION_SLOTS, LIBRARY_SLOTS, FUNCTION_SLOTS = 32, 96, 384
TEXT_VALUES = ('numstrings', 'avlength', 'printables', 'entropy', 'paths', 'urls', 'registry', 'MZ')
HEADER_VALUES = (
    'major_linker_version', 'minor_linker_version', 'major_operating_system_version',
    'minor_operating_system_version', 'major_image_version', 'minor_image_version', 'major_subsystem_version',
    'minor_subsystem_version', 'sizeof_code', 'sizeof_headers', 'sizeof_heap_commit',
)
SECTION_VALUES = (
    'sections', 'empty_sections', 'unnamed_sections', 'executable_sections', 'writable_sections',
    'writable_code', 'highest_entropy', 'lowest_entropy', 'average_entropy', 'code_entropy', 'code_share',
    'grows_in_memory', 'raw_size', 'loaded_size', 'after_sections',
)

NAMES: list[str] = [
    'size', 'entropy', 'exports', 'imports', 'libraries',
    *(f'text_{name}' for name in TEXT_VALUES),
    *(f'header_{name}' for name in HEADER_VALUES),
    'is_64_bit',
    *(f'machine_{name}' for name in MACHINES.values()),
    *(f'subsystem_{name}' for name in SUBSYSTEMS.values()),
    *(f'flag_{name}' for name in FILE_FLAGS.values()),
    *(f'dll_{name}' for name in DLL_FLAGS.values()),
    *(f'section_{name}' for name in SECTION_VALUES),
    *(f'directory_{name}' for name in DIRECTORIES),
    *(f'section_size_{i}' for i in range(SECTION_SLOTS)),
    *(f'section_entropy_{i}' for i in range(SECTION_SLOTS)),
    *(f'library_{i}' for i in range(LIBRARY_SLOTS)),
    *(f'function_{i}' for i in range(FUNCTION_SLOTS)),
    *(f'byte_{i}' for i in range(256)),
    *(f'byte_entropy_{i}' for i in range(256)),
    *(f'character_{i}' for i in range(96)),
]


def slot(name: str, slots: int) -> int:
    """The same place for the same name, on every computer."""
    return crc32(name.encode('utf-8', 'replace')) % slots


def function_key(library: str, function: str) -> str:
    return f'{library.lower()}:{function}'


def share_of(counts) -> np.ndarray:
    counts = np.asarray(counts, dtype=np.float64)
    return counts / (counts.sum() or 1)


def to_vector(program: dict[str, Any]) -> np.ndarray:
    """The values of one program, in the order of NAMES."""
    general, strings = program['general'], program['strings']
    coff, optional = program['header']['coff'], program['header']['optional']
    sections, imports = program['section']['sections'], program['imports']
    file_flags, dll_flags = set(coff['characteristics']), set(optional['dll_characteristics'])

    by_name = np.zeros((2, SECTION_SLOTS))
    for section in sections:
        at = slot(section['name'], SECTION_SLOTS)
        by_name[0, at] += section['size']
        by_name[1, at] = max(by_name[1, at], section['entropy'])
    libraries, functions = np.zeros(LIBRARY_SLOTS), np.zeros(FUNCTION_SLOTS)
    for library, names in imports.items():
        libraries[slot(library.lower(), LIBRARY_SLOTS)] += 1
        for name in names:
            functions[slot(function_key(library, name), FUNCTION_SLOTS)] += 1

    values = [
        general['size'], entropy_of(np.asarray(program['histogram'])), general['exports'],
        sum(map(len, imports.values())), len(imports),
        *(strings[name] for name in TEXT_VALUES),
        *(optional[name] for name in HEADER_VALUES),
        optional['magic'] == 'PE32_PLUS',
        *(coff['machine'] == name for name in MACHINES.values()),
        *(optional['subsystem'] == name for name in SUBSYSTEMS.values()),
        *(name in file_flags for name in FILE_FLAGS.values()),
        *(name in dll_flags for name in DLL_FLAGS.values()),
        *_section_values(sections, general['size'], optional['sizeof_headers']),
        *(directory['size'] for directory in program['datadirectories'][:len(DIRECTORIES)]),
        *[0] * (len(DIRECTORIES) - len(program['datadirectories'])),
    ]
    return np.concatenate([
        np.asarray(values, dtype=np.float64), by_name.ravel(), libraries, functions,
        share_of(program['histogram']), share_of(program['byteentropy']), share_of(strings['printabledist']),
    ]).astype(np.float32)


def _section_values(sections: list[dict], size: int, headers: int) -> list[float]:
    if not sections:
        return [0] * len(SECTION_VALUES)
    entropies = [section['entropy'] for section in sections]
    code = [section for section in sections if 'MEM_EXECUTE' in section['props']]
    raw = sum(section['size'] for section in sections)
    loaded = sum(section['vsize'] for section in sections)
    return [
        len(sections),
        sum(not section['size'] for section in sections),
        sum(not section['name'] for section in sections),
        len(code),
        sum('MEM_WRITE' in section['props'] for section in sections),
        sum('MEM_WRITE' in section['props'] for section in code),
        max(entropies), min(entropies), sum(entropies) / len(entropies),
        max((section['entropy'] for section in code), default=0),
        sum(section['size'] for section in code) / max(raw, 1),
        max(section['vsize'] / max(section['size'], 512) for section in sections),
        raw, loaded,
        size - raw - headers,
    ]
