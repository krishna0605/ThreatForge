"""The reasons must fit what the program really contains."""
import os

from app.features.programs import read_program, to_vector
from app.services import reasons
from tests.samples import program

INJECT = {'KERNEL32.dll': ['OpenProcess', 'VirtualAllocEx', 'WriteProcessMemory', 'CreateRemoteThread']}


def raised_by(data, *topics):
    """The reasons when the values of these topics raised the rating, strongest first."""
    read = read_program(data)
    moved = to_vector(read) * 0.0
    for strength, topic in enumerate(reversed(topics), 1):
        moved[reasons.TOPICS == topic] = strength / (reasons.TOPICS == topic).sum()
    return reasons.reasons_for(read, moved)


def test_gives_reasons_in_plain_words():
    packed = program(INJECT, code=os.urandom(5000))
    said = raised_by(packed, 'sections', 'functions', 'signature')
    assert said[0] in ('Its code is packed or encrypted (7.9 of 8)', 'Its code is packed or encrypted (8.0 of 8)')
    assert said[1].startswith('It uses ') and 'WriteProcessMemory' in said[1]
    assert said[2] == 'It has no digital signature'
    assert raised_by(program({}), 'functions') == ['It names no Windows functions, which hides what it does']
    assert raised_by(program(writable_code=True), 'sections') == ['Its code can change itself while it runs']
    assert raised_by(program()) == []
