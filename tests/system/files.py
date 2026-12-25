"""The files of the system check, each with the result it has to get.

Everything is made in memory when the check runs. The imitations of harmful files do nothing:
they only carry the marks that the scanner looks for. The real programs are small starters that
come with Python.
"""
import io
import random
import struct
import sysconfig
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image

from tests import traffic_samples as traffic
from tests.samples import program

CLEAN, SUSPICIOUS, MALICIOUS, INCOMPLETE = 'clean', 'suspicious', 'malicious', 'incomplete'
WARNED = (SUSPICIOUS, MALICIOUS)


@dataclass
class File:
    name: str
    data: bytes = field(repr=False)
    verdicts: tuple[str, ...] = (CLEAN,)
    found_by: str | None = None  # the check that has to report it
    says: str = ''               # part of the title of a finding
    signature: str | None = None  # what the check of the signature has to answer


# ── Pictures ─────────────────────────────────────────────────────────

def scene(width=640, height=420, colours=3, seed=1):
    """A made-up photo: soft shapes, light from one side and the noise of a camera."""
    chance = np.random.default_rng(seed)
    y, x = np.mgrid[0:height, 0:width]
    layers = []
    for _ in range(colours):
        layer = 60 + 90 * x / width + 40 * np.sin(y / 23 + chance.random() * 6) + 25 * np.sin(x / 9 + y / 31)
        for _ in range(12):
            cx, cy, r = chance.integers(0, width), chance.integers(0, height), chance.integers(8, 60)
            layer = np.where((x - cx) ** 2 + (y - cy) ** 2 < r * r, chance.integers(20, 235) + (x - cx) / 3, layer)
        layers.append(layer + chance.normal(0, 1.6, layer.shape))
    return np.clip(np.stack(layers, axis=2), 0, 255).astype(np.uint8)


def chart():
    """A drawn picture with large even areas."""
    values = np.full((420, 640, 3), 255, np.uint8)
    for number, height in enumerate((120, 260, 180, 330, 90, 210)):
        values[400 - height:400, 40 + number * 95:110 + number * 95] = (30 + 30 * number, 110, 220)
    values[400:403] = 60
    return values


def with_hidden_data(values, share):
    chance, flat = np.random.default_rng(2), values.copy().reshape(-1)
    count = int(len(flat) * share)
    flat[:count] = (flat[:count] & 0xFE) | chance.integers(0, 2, count, dtype=np.uint8)
    return flat.reshape(values.shape)


def picture(values, kind='PNG', **options):
    file = io.BytesIO()
    Image.fromarray(values[:, :, 0] if values.shape[2] == 1 else values).save(file, kind, **options)
    return file.getvalue()


# ── Documents, archives, sound ───────────────────────────────────────

LETTER = 'Dear team, the meeting moves to Thursday at ten. Please bring the numbers of last month. ' * 12


def packed(members: dict[str, bytes | str], method=zipfile.ZIP_DEFLATED) -> bytes:
    file = io.BytesIO()
    with zipfile.ZipFile(file, 'w', method) as archive:
        for name, content in members.items():
            archive.writestr(zipfile.ZipInfo(name), content)
    return file.getvalue()


def pdf() -> bytes:
    text = f'BT /F1 12 Tf 72 720 Td ({LETTER[:90]}) Tj ET'
    parts = [
        '<< /Type /Catalog /Pages 2 0 R >>', '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
        '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>',
        f'<< /Length {len(text)} >>\nstream\n{text}\nendstream', '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
    ]
    data, places = b'%PDF-1.4\n', []
    for number, part in enumerate(parts, 1):
        places.append(len(data))
        data += f'{number} 0 obj\n{part}\nendobj\n'.encode()
    table = ''.join(f'{place:010} 00000 n \n' for place in places)
    return data + (f'xref\n0 {len(parts) + 1}\n0000000000 65535 f \n{table}trailer\n<< /Size {len(parts) + 1} /Root 1 0 R >>\n'
                   f'startxref\n{len(data)}\n%%EOF\n').encode()


OFFICE = '<?xml version="1.0"?><{0} xmlns="http://schemas.openxmlformats.org/{1}">{2}</{0}>'
WORD = packed({
    '[Content_Types].xml': OFFICE.format('Types', 'package/2006/content-types', ''),
    'word/document.xml': OFFICE.format('document', 'wordprocessingml/2006/main', LETTER),
})
TABLE = packed({
    '[Content_Types].xml': OFFICE.format('Types', 'package/2006/content-types', ''),
    'xl/worksheets/sheet1.xml': OFFICE.format('worksheet', 'spreadsheetml/2006/main', '<c><v>42</v></c>' * 300),
})


def sound() -> bytes:
    samples = (np.sin(np.arange(22050) / 9) * 9000).astype('<i2').tobytes()
    return b'RIFF' + struct.pack('<I', 36 + len(samples)) + b'WAVEfmt ' + struct.pack(
        '<IHHIIHH', 16, 1, 1, 22050, 44100, 2, 16) + b'data' + struct.pack('<I', len(samples)) + samples


SIGNED = Path(__file__).parent / 'signed'
GENUINE, SELF_MADE = (SIGNED / 'genuine.dll').read_bytes(), (SIGNED / 'self_made.exe').read_bytes()


def noise(size, seed=5) -> bytes:
    return random.Random(seed).randbytes(size)


# ── Captures ─────────────────────────────────────────────────────────

def pcapng(events) -> bytes:
    """The same packets in the newer format."""
    def block(kind, body):
        size = 12 + len(body)
        return struct.pack('<II', kind, size) + body + struct.pack('<I', size)

    parts = [block(0x0A0D0D0A, struct.pack('<IHHq', 0x1A2B3C4D, 1, 0, -1)), block(1, struct.pack('<HHI', 1, 0, 65535))]
    for time, data in sorted(events, key=lambda event: event[0]):
        at = int((1_700_000_000 + time) * 1e6)
        real = 14 + int.from_bytes(data[16:18], 'big')
        filled = data + b'\0' * (-len(data) % 4)
        parts.append(block(6, struct.pack('<IIIII', 0, at >> 32, at & 0xFFFFFFFF, len(data), real) + filled))
    return b''.join(parts)


# ── The list ─────────────────────────────────────────────────────────

def ordinary() -> list[File]:
    """Nothing here may cause a warning."""
    library = Path(sysconfig.get_path('purelib'))
    starters = sorted(path for path in library.rglob('*.exe') if path.stat().st_size > 1000)
    photo = picture(scene(), 'JPEG', quality=90)
    video = struct.pack('>I', 24) + b'ftypmp42' + noise(9000)
    frames = [Image.fromarray(scene(200, 140, seed=seed)) for seed in (1, 2, 3)]
    animation = io.BytesIO()
    frames[0].save(animation, 'GIF', save_all=True, append_images=frames[1:])
    return [
        *(File(path.name, path.read_bytes()) for path in starters),
        File('genuine.dll', GENUINE, signature='genuine'),
        File('self_made.exe', SELF_MADE, signature='unknown'),
        File('unsigned.exe', program(), signature='none'),
        File('letter.pdf', pdf()),
        File('letter.docx', WORD),
        File('budget.xlsx', TABLE),
        File('letter.doc', b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1' + bytes(504) + LETTER.encode('utf-16-le')),
        File('notes.txt', LETTER.encode()),
        File('customers.csv', b'name,city,since\n' + b'Example Ltd,Pune,2021\n' * 200),
        File('settings.json', b'{"theme": "dark", "language": "en", "pages": [1, 2, 3]}'),
        File('feed.xml', b'<?xml version="1.0"?><items><item link="https://www.example.com/news">News</item></items>'),
        File('photo.png', picture(scene())),
        File('grey.png', picture(scene(colours=1, seed=3))),
        File('photo.bmp', picture(scene(seed=4), 'BMP')),
        File('chart.png', picture(chart())),
        File('icon.png', picture(scene(48, 48, seed=5))),
        File('photo.jpg', photo),
        File('photo-with-video.jpg', photo + video),
        File('animation.gif', animation.getvalue()),
        File('report.zip', packed({'report.pdf': pdf(), 'photo.jpg': photo, 'read me.txt': LETTER})),
        File('backup.7z', b'7z\xbc\xaf\x27\x1c' + noise(30_000)),
        File('backup.rar', b'Rar!\x1a\x07\x01\x00' + noise(30_000)),
        File('sort.py', b'import csv\n\nrows = sorted(csv.reader(open("customers.csv")))\nprint(len(rows))\n'),
        File('menu.js', b'document.querySelector("#menu").addEventListener("click", () => open("https://www.example.com/"));\n'),
        File('build.sh', b'#!/bin/sh\nset -e\nnpm ci\nnpm run build\n'),
        File('clean.bat', b'@echo off\r\ncmd.exe /c dir *.tmp\r\ndel *.tmp\r\n'),
        File('report.ps1', b'Get-ChildItem | Sort-Object Length | Export-Csv sizes.csv\r\n'),
        File('tone.wav', sound()),
        File('song.mp3', b'ID3\x04\x00\x00\x00\x00\x00\x00' + (b'\xff\xfb\x90\x64' + noise(413)) * 60),
        File('browsing.pcap', traffic.pcap(traffic.browsing())),
        File('long-browsing.pcap', traffic.pcap(traffic.browsing(900, seed=7))),
        File('browsing.pcapng', pcapng(traffic.browsing(200, seed=3))),
        File('names.pcap', traffic.pcap([event for at in range(40) for event in traffic.question(at * 3, 'www.example.com')])),
    ]


def imitations() -> list[File]:
    """Harmless files that carry the marks of harmful ones."""
    test_file = ''.join(('X5O!P%@AP[4', '\\PZX54(P^)7CC)7}', '$EICAR', '-STANDARD-', 'ANTIVIRUS-', 'TEST-FILE!', '$H+H*')).encode()
    note = 'All your important files are encrypted. Pay with Bitcoin.'.encode('utf-16-le')
    jpeg, png = picture(scene(), 'JPEG'), picture(scene(seed=8))
    kinds = {'port_scan': 'Port scan', 'address_scan': 'Search for other computers', 'flood': 'Flood of traffic', 'password_guessing': 'Password guessing'}
    return [
        File('test-file.txt', test_file, (MALICIOUS,), 'rules'),
        File('test-file.bin', test_file + b'\r\n', (MALICIOUS,), 'rules'),
        File('packed.exe', program(name='UPX0', code=noise(60_000), writable_code=True, extra=b'UPX!'), WARNED, 'rules'),
        File('random-code.exe', program(code=noise(80_000)), WARNED, 'program', 'Packed code'),
        File('changed.dll', GENUINE[:3000] + bytes([GENUINE[3000] ^ 1]) + GENUINE[3001:], WARNED, 'signature', 'Changed after', 'changed'),
        File('invoice.pdf', program(), WARNED, 'file', 'Program with a .pdf name'),
        File('holiday.jpg', program(), WARNED, 'file', 'Program with a .jpg name'),
        File('note.exe', program(text=note), WARNED, 'rules'),
        File('documents.zip', packed({'invoice.pdf.exe': program()}), WARNED, 'rules'),
        File('fifth-used.png', picture(with_hidden_data(scene(seed=9), 0.25)), WARNED, 'hidden_data', 'hidden in the colors'),
        File('half-used.bmp', picture(with_hidden_data(scene(seed=10), 0.5), 'BMP'), WARNED, 'hidden_data', 'hidden in the colors'),
        File('all-used.png', picture(with_hidden_data(scene(colours=1, seed=11), 1)), WARNED, 'hidden_data', 'hidden in the colors'),
        File('photo-with-archive.jpg', jpeg + packed({'plan.txt': LETTER}), WARNED, 'hidden_data', 'attachment'),
        File('photo-with-program.png', png + program(), WARNED, 'hidden_data', 'attachment'),
        *(File(f'{kind}-{number}.pcap', traffic.pcap(events), WARNED, 'network', kinds[kind])
          for kind, attacks in traffic.ATTACKS.items() for number, events in enumerate(attacks, 1)),
        File('port-scan.pcapng', pcapng(traffic.port_scan()), WARNED, 'network', 'Port scan'),
    ]


def damaged() -> list[File]:
    """A check cannot finish on these, so they must never be called clean."""
    return [
        File('damaged.png', picture(scene())[:20_000], (INCOMPLETE,)),
        File('damaged.exe', b'MZ' + LETTER.encode(), (INCOMPLETE,)),
        File('damaged.pcap', traffic.pcap(traffic.browsing(20))[:24] + noise(400), (INCOMPLETE,)),
    ]


def everything() -> list[File]:
    return ordinary() + imitations() + damaged()
