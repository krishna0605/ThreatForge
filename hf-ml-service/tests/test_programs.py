"""Tests for the reader of Windows programs."""
import os
import random
import time

import numpy as np
import pefile
import pytest

from app.features.programs import NAMES, read_program, to_vector
from tests.samples import program

INJECT = {'KERNEL32.dll': ['OpenProcess', 'WriteProcessMemory'], 'WS2_32.dll': [23, 'send']}


def values_of(data: bytes) -> dict:
    return dict(zip(NAMES, to_vector(read_program(data)).tolist()))


@pytest.mark.parametrize('wide', [True, False])
def test_reads_what_another_reader_reads(wide):
    data = program(INJECT, wide=wide, writable_code=True, name='UPX0', extra=b'attached' * 9)
    mine, other = read_program(data), pefile.PE(data=data)

    assert mine['imports'] == {
        entry.dll.decode(): [f'ordinal{one.ordinal}' if one.import_by_ordinal else one.name.decode() for one in entry.imports]
        for entry in other.DIRECTORY_ENTRY_IMPORT
    } == {'KERNEL32.dll': ['OpenProcess', 'WriteProcessMemory'], 'WS2_32.dll': ['ordinal23', 'send']}
    assert [(s['name'], s['size'], s['vsize']) for s in mine['section']['sections']] == \
        [(s.Name.rstrip(b'\0').decode(), s.SizeOfRawData, s.Misc_VirtualSize) for s in other.sections]
    assert mine['header']['optional']['sizeof_code'] == other.OPTIONAL_HEADER.SizeOfCode
    assert mine['header']['coff']['machine'] == ('AMD64' if wide else 'I386')
    assert (mine['header']['optional']['magic'] == 'PE32_PLUS') == wide


def test_gives_every_value_a_name():
    vector = to_vector(read_program(program()))
    assert vector.dtype == np.float32
    assert len(vector) == len(NAMES) == len(set(NAMES))
    assert np.isfinite(vector).all()


def test_sees_packed_code_and_attached_data():
    plain, packed = values_of(program()), values_of(program(code=os.urandom(40_000), writable_code=True, extra=b'x' * 5000))
    assert plain['section_code_entropy'] < 1 < 7.9 < packed['section_code_entropy']
    assert (plain['section_writable_code'], packed['section_writable_code']) == (0, 1)
    assert packed['section_after_sections'] - plain['section_after_sections'] == 5000


def test_counts_text_like_the_data_set():
    text = read_program(program(text=b'\0C:\\temp\0http://a.example/x\0HKEY_USERS\0abc\0'))['strings']
    assert (text['paths'], text['urls'], text['registry']) == (1, 1, 1)
    assert text['numstrings'] >= 3
    assert text['printables'] == text['printabledist'].sum()
    assert text['avlength'] == text['printables'] / text['numstrings']


@pytest.mark.parametrize('data', [b'', b'MZ', b'MZ' + b'\0' * 500, b'MZ' + b'\xff' * 500, b'%PDF-1.7' + b'\0' * 500, b'PK\3\4' * 90])
def test_other_files_are_not_programs(data):
    assert read_program(data) is None


def test_survives_damaged_programs():
    whole, chance = program(INJECT), random.Random(7)
    for _ in range(400):
        data = bytearray(whole[:chance.randrange(300, len(whole))] if chance.random() < 0.4 else whole)
        for _ in range(chance.randrange(1, 12)):
            data[chance.randrange(60, min(len(data), 2600))] = chance.randrange(256)
        read = read_program(bytes(data))
        if read is not None:
            assert np.isfinite(to_vector(read)).all()


def test_stops_at_very_long_lists():
    # More functions than any real program asks for.
    data = program({f'LIB{i}.dll': [f'F{j}' for j in range(200)] for i in range(300)})
    started = time.perf_counter()
    read = read_program(data)
    assert sum(map(len, read['imports'].values())) == 20_000
    assert time.perf_counter() - started < 2


def test_a_large_program_is_read_quickly():
    data = program(code=os.urandom(1024) * 1024 * 20)
    started = time.perf_counter()
    to_vector(read_program(data))
    assert time.perf_counter() - started < 3
