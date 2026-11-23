"""Builds a small, harmless Windows program for tests. It has a valid structure and no working code."""
import struct

SECTION, FILE = 0x1000, 0x200


def _pad(data: bytes, size: int) -> bytes:
    return data + b'\0' * (-len(data) % size)


def program(imports=None, code=b'\x90' * 600, name='.text', wide=True, writable_code=False, extra=b'', text=b'') -> bytes:
    """A Windows program that asks for the given functions: {'KERNEL32.dll': ['Sleep', 7]}."""
    imports = imports if imports is not None else {'KERNEL32.dll': ['Sleep', 'ExitProcess']}
    entry = 8 if wide else 4
    base = 2 * SECTION if len(code) <= SECTION else SECTION + len(_pad(code, SECTION))

    # The import table: libraries, then one list of functions each, then the names.
    lists_at = 20 * (len(imports) + 1)
    names_at = lists_at + sum(entry * (len(functions) + 1) for functions in imports.values())
    table, lists, names = b'', b'', b''
    for library, functions in imports.items():
        first = base + lists_at + len(lists)
        for function in functions:
            if isinstance(function, int):
                value = function | 1 << (entry * 8 - 1)
            else:
                value = base + names_at + len(names)
                names += b'\0\0' + function.encode() + b'\0'
            lists += value.to_bytes(entry, 'little')
        lists += b'\0' * entry
        table += struct.pack('<5I', first, 0, 0, base + names_at + len(names), first)
        names += library.encode() + b'\0'
    data = table + b'\0' * 20 + lists + names + text

    parts = [
        (name, code, SECTION, 0x60000020 | (0x80000000 if writable_code else 0)),
        ('.rdata', data, base, 0x40000040),
    ]
    optional = 240 if wide else 224
    headers_size = 1024
    head = b'MZ' + b'\0' * 58 + struct.pack('<I', 64)
    head += b'PE\0\0' + struct.pack('<HHIIIHH', 0x8664 if wide else 0x14C, len(parts), 0, 0, 0, optional, 0x22 if wide else 0x102)
    head += struct.pack('<HBBIIII', 0x20B if wide else 0x10B, 14, 30, len(_pad(code, FILE)), 0, 0, SECTION)
    head += struct.pack('<IQ', SECTION, 0x140000000) if wide else struct.pack('<III', SECTION, base, 0x400000)
    head += struct.pack('<IIHHHHHHIIIIHH', SECTION, FILE, 6, 0, 0, 0, 6, 0, 0, base + SECTION * 4, headers_size, 0, 3, 0x8160)
    head += struct.pack('<4Q' if wide else '<4I', 0x100000, 0x1000, 0x100000, 0x1000) + struct.pack('<II', 0, 16)
    head += struct.pack('<4I', 0, 0, base, len(table) + 20) + b'\0' * 112
    body, offset = b'', headers_size
    for title, content, address, flags in parts:
        raw = _pad(content, FILE)
        head += struct.pack('<8sIIIIIIHHI', title.encode(), len(content), address, len(raw), offset, 0, 0, 0, 0, flags)
        body += raw
        offset += len(raw)
    return head.ljust(headers_size, b'\0') + body + extra
