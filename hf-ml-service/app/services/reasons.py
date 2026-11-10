"""Says in plain words why the program model gave a high rating."""
from typing import Any

import numpy as np

from app.features.programs import (
    FUNCTION_SLOTS, LIBRARY_SLOTS, NAMES, function_key, slot,
)

MOST_REASONS = 4
SMALLEST_SHARE = 0.08
PACKED = 7.2


def _topic(name: str) -> str:
    for start, topic in (
        ('byte_', 'bytes'), ('entropy', 'bytes'), ('section_', 'sections'), ('function_', 'functions'),
        ('library_', 'functions'), ('imports', 'functions'), ('libraries', 'functions'), ('text_', 'text'),
        ('character_', 'text'), ('directory_CERTIFICATE', 'signature'), ('directory_RESOURCE', 'resources'),
        ('size', 'size'),
    ):
        if name.startswith(start):
            return topic
    return 'header'


TOPICS = np.array([_topic(name) for name in NAMES])
FIRST_FUNCTION = NAMES.index('function_0')
FIRST_LIBRARY = NAMES.index('library_0')


def reasons_for(program: dict[str, Any], moved: np.ndarray) -> list[str]:
    """The topics that raised the rating most, strongest first."""
    totals = {topic: float(moved[TOPICS == topic].sum()) for topic in dict.fromkeys(TOPICS)}
    raised = sum(total for total in totals.values() if total > 0)
    strongest = sorted(totals, key=totals.get, reverse=True)[:MOST_REASONS]
    return [_say(topic, program, moved) for topic in strongest if totals[topic] > SMALLEST_SHARE * raised > 0]


def _say(topic: str, program: dict[str, Any], moved: np.ndarray) -> str:
    sections = program['section']['sections']
    sizes = {directory['name']: directory['size'] for directory in program['datadirectories']}
    if topic == 'sections':
        code = [section for section in sections if 'MEM_EXECUTE' in section['props']]
        packed = max((section['entropy'] for section in code), default=0)
        if packed > PACKED:
            return f'Its code is packed or encrypted ({packed:.1f} of 8)'
        if any('MEM_WRITE' in section['props'] for section in code):
            return 'Its code can change itself while it runs'
        return 'Its parts are laid out in an unusual way'
    if topic == 'functions':
        if not program['imports']:
            return 'It names no Windows functions, which hides what it does'
        names = _telling_functions(program['imports'], moved)
        return f"It uses {', '.join(names)}" if names else 'The Windows libraries it uses'
    if topic == 'signature':
        return 'Its digital signature is unusual' if sizes['CERTIFICATE_TABLE'] else 'It has no digital signature'
    if topic == 'resources':
        return 'Its icons and version details are unusual' if sizes['RESOURCE_TABLE'] else \
            'It has no icon and no version details'
    return {
        'bytes': 'Its bytes are spread like those of known malware',
        'text': 'The text inside it resembles that of known malware',
        'size': 'Its size is typical of known malware',
        'header': 'Details in its header are unusual',
    }[topic]


def _telling_functions(imports: dict[str, list[str]], moved: np.ndarray, most: int = 4) -> list[str]:
    """The functions of this program behind the values that raised the rating most."""
    strength: dict[str, float] = {}
    for library, functions in imports.items():
        extra = moved[FIRST_LIBRARY + slot(library.lower(), LIBRARY_SLOTS)] / max(len(functions), 1)
        for function in functions:
            if function and not function.startswith('ordinal') and function.isascii() and function.isprintable():
                place = FIRST_FUNCTION + slot(function_key(library, function), FUNCTION_SLOTS)
                strength[function[:60]] = max(strength.get(function[:60], 0), float(moved[place] + extra))
    best = sorted(strength, key=strength.get, reverse=True)[:most]
    return [name for name in best if strength[name] > 0]
