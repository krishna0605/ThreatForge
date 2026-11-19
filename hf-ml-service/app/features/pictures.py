"""Looks for data hidden in a picture.

Two places are checked: what follows after the end of the picture, and the lowest bit of every
colour value. For the lowest bits three published methods each estimate how much was replaced:
RS analysis (Fridrich, 2001), sample pairs (Dumitrescu, 2003) and weighted stego (Fridrich, 2004).
"""
import io
import struct
from typing import Any

import numpy as np
from PIL import Image

FEATURE_SET = 'pictures-1'

# More than this is not needed for a sure answer, so large pictures are read in part.
MOST_VALUES = 1_500_000
MOST_PIXELS = 80_000_000
BANDS = 8
SMALLEST_SIDE = 32

LOSSLESS = {'PNG', 'BMP', 'TIFF'}

NAMES = [
    *(f'{method}_{part}' for method in ('rs', 'pairs', 'weighted')
      for part in ('whole', 'highest_channel', 'highest_band', 'lowest_band', 'second_band')),
    *(f'evenness_{part}' for part in ('whole', 'lowest_channel', 'lowest_band', 'highest_band')),
    'agreement', 'noise', 'flat', 'extremes', 'values_used', 'channels', 'pixels', 'ones',
]


# ── The end of the picture ───────────────────────────────────────────

def end_of(data: bytes) -> int | None:
    """Where the picture ends. None when the file is cut off or of another kind."""
    try:
        if data.startswith(b'\x89PNG\r\n\x1a\n'):
            return _end_of_png(data)
        if data.startswith(b'\xff\xd8'):
            return _end_of_jpeg(data)
        if data.startswith((b'GIF87a', b'GIF89a')):
            return _end_of_gif(data)
        if data.startswith(b'BM'):
            size = struct.unpack_from('<I', data, 2)[0]
            return size if 26 <= size <= len(data) else None
        if data.startswith(b'RIFF') and data[8:12] == b'WEBP':
            size = struct.unpack_from('<I', data, 4)[0] + 8
            return size + size % 2 if size <= len(data) else None
    except (IndexError, struct.error):
        pass
    return None


def _end_of_png(data: bytes) -> int | None:
    at = 8
    while at + 12 <= len(data):
        size, kind = struct.unpack_from('>I4s', data, at)
        at += 12 + size
        if kind == b'IEND':
            return at
    return None


def _end_of_jpeg(data: bytes) -> int | None:
    at = 2
    while True:
        at = data.find(b'\xff', at)
        if at < 0 or at + 1 >= len(data):
            return None
        marker = data[at + 1]
        if marker == 0xD9:
            return at + 2
        if marker in (0x00, 0x01, 0xFF) or 0xD0 <= marker <= 0xD8:
            at += 1 if marker == 0xFF else 2
            continue
        # Every other part says how long it is. The picture itself follows without a length.
        at += 2 + struct.unpack_from('>H', data, at + 2)[0]


def _end_of_gif(data: bytes) -> int | None:
    def skip_blocks(at):
        while data[at]:
            at += data[at] + 1
        return at + 1

    def table(flags):
        return 3 << ((flags & 7) + 1) if flags & 0x80 else 0

    at = 13 + table(data[10])
    while True:
        if data[at] == 0x3B:
            return at + 1
        if data[at] == 0x21:
            at = skip_blocks(at + 2)
        elif data[at] == 0x2C:
            at = skip_blocks(at + 10 + table(data[at + 9]) + 1)
        else:
            return None


ATTACHED = (
    (b'PK\x03\x04', 'zip archive'), (b'7z\xbc\xaf\x27\x1c', '7-Zip archive'), (b'Rar!', 'RAR archive'),
    (b'\x1f\x8b', 'gzip archive'), (b'MZ', 'Windows program'), (b'\x7fELF', 'Linux program'), (b'%PDF', 'PDF document'),
    (b'\xff\xd8\xff', 'picture'), (b'\x89PNG', 'picture'), (b'GIF8', 'picture'),
)


def attached_to(data: bytes) -> dict[str, Any] | None:
    """What follows after the end of the picture, if it is more than filling."""
    end = end_of(data)
    rest = data[end:] if end is not None else b''
    if len(rest.strip(b'\0\r\n \xff')) < 2:
        return None
    told = rest.strip(b'\0\r\n ')
    kind = next((name for start, name in ATTACHED if told.startswith(start)), None)
    if kind is None and (b'ftyp' in rest[:32] or b'MotionPhoto_Data' in rest):
        kind = 'video'
    if kind is None and told.endswith(b'SEFT'):
        kind = 'camera details'
    if kind is None:
        head = told[:4096]
        readable = sum(32 <= byte < 127 or byte in (9, 10, 13) for byte in head) / len(head)
        kind = 'text' if readable > 0.95 else 'unknown data'
    return {'kind': kind, 'size': len(rest), 'at': end}


# ── The lowest bits ──────────────────────────────────────────────────

def read_picture(data: bytes) -> dict[str, Any]:
    """The picture as rows of colour values, or the reason why its bits say nothing."""
    try:
        with Image.open(io.BytesIO(data)) as picture:
            kind, size = picture.format, picture.size
            about = {'format': kind, 'width': size[0], 'height': size[1]}
            if kind not in LOSSLESS:
                return {**about, 'reason': f'{kind} compression changes the lowest bits, so they say nothing.'}
            if picture.mode not in ('RGB', 'RGBA', 'L', 'LA'):
                return {**about, 'reason': 'This picture uses a colour table, so its lowest bits say nothing.'}
            if min(size) < SMALLEST_SIDE:
                return {**about, 'reason': 'The picture is too small for a sure answer.'}
            if size[0] * size[1] > MOST_PIXELS:
                return {**about, 'reason': 'The picture is too large for this check.'}
            values = np.asarray(picture)
    except Exception:
        return {'error': 'This picture could not be read'}
    values = values[:, :, None] if values.ndim == 2 else values[:, :, :3 if values.shape[2] > 2 else 1]
    if values.shape[2] == 3 and (values[:, :, 0] == values[:, :, 1]).all() and (values[:, :, 1] == values[:, :, 2]).all():
        values = values[:, :, :1]
    return {**about, 'values': values}


def _some_rows(channel: np.ndarray) -> np.ndarray:
    """At most MOST_VALUES values, as whole rows from every band of the picture."""
    rows, width = channel.shape
    keep = max(BANDS * 4, min(rows, MOST_VALUES // width))
    if keep >= rows:
        return channel
    band, taken = rows / BANDS, keep // BANDS
    return np.concatenate([channel[int(band * i):int(band * i) + taken] for i in range(BANDS)])


def _by_band(rows: np.ndarray) -> np.ndarray:
    """Adds up the values of all rows in each band. The first row of the result is the whole."""
    parts = np.array([part.sum(axis=0) for part in np.array_split(rows, BANDS)], dtype=np.float64)
    return np.vstack([parts.sum(axis=0), parts])


def _smaller_root(a, b, c) -> np.ndarray:
    """The solution of ax² + bx + c = 0 that lies nearer to zero."""
    with np.errstate(divide='ignore', invalid='ignore'):
        under = np.sqrt(np.maximum(b * b - 4 * a * c, 0))
        roots = np.stack([(-b + under) / (2 * a), (-b - under) / (2 * a)])
        root = np.where(np.abs(roots[0]) < np.abs(roots[1]), roots[0], roots[1])
        simple = -c / b
    root = np.where(np.isfinite(root), root, simple)
    return np.where(np.isfinite(root), root, 0)


def sample_pairs(channel: np.ndarray) -> np.ndarray:
    """Share of replaced bits, from how neighbouring values relate."""
    u, v = channel[:, :-1], channel[:, 1:]
    even, less, more = (v & 1) == 0, u < v, u > v
    same = (u >> 1) == (v >> 1)
    x = (even & less) | (~even & more)
    y = (even & more) | (~even & less)
    counts = _by_band(np.stack([same.sum(1), x.sum(1), y.sum(1), np.full(len(u), u.shape[1])], axis=1))
    same, x, y, pairs = counts.T
    return np.clip(_smaller_root(same / 2, 2 * x - pairs, y - x), -1, 1.5)


def rs_analysis(channel: np.ndarray) -> np.ndarray:
    """Share of replaced bits, from how smoothness changes when bits are flipped."""
    width = channel.shape[1] // 4 * 4
    groups = channel[:, :width].astype(np.int16).reshape(len(channel), -1, 4)

    def rough(values):
        return np.abs(np.diff(values, axis=2)).sum(axis=2)

    def balance(values):
        before = rough(values)
        up, down = values.copy(), values.copy()
        up[:, :, 1:3] ^= 1
        down[:, :, 1:3] = ((down[:, :, 1:3] + 1) ^ 1) - 1
        return [np.sign(rough(changed) - before).sum(axis=1) for changed in (up, down)]

    first, turned = balance(groups), balance(groups ^ 1)
    counts = _by_band(np.stack([*first, *turned], axis=1))
    plus, minus, plus_turned, minus_turned = counts.T
    z = _smaller_root(2 * (plus_turned + plus), minus - minus_turned - plus_turned - 3 * plus, plus - minus)
    with np.errstate(divide='ignore', invalid='ignore'):
        share = z / (z - 0.5)
    return np.clip(np.where(np.isfinite(share), share, 0), -1, 1.5)


def weighted_stego(channel: np.ndarray) -> np.ndarray:
    """Share of replaced bits, from how far values lie from what their neighbours suggest."""
    wide = channel.astype(np.float32)
    up, down, left, right = wide[:-2, 1:-1], wide[2:, 1:-1], wide[1:-1, :-2], wide[1:-1, 2:]
    middle = wide[1:-1, 1:-1]
    around = (up + down + left + right) / 4
    spread = ((up - around) ** 2 + (down - around) ** 2 + (left - around) ** 2 + (right - around) ** 2) / 4
    weight = 1 / (5 + spread)
    turned = 2 * (channel[1:-1, 1:-1] & 1).astype(np.float32) - 1
    top, bottom = _by_band(np.stack([(weight * turned * (middle - around)).sum(1), weight.sum(1)], axis=1)).T
    return np.clip(2 * top / np.maximum(bottom, 1e-9), -1, 1.5)


def evenness(channel: np.ndarray) -> np.ndarray:
    """How unequal the two values of each pair (2n, 2n+1) are. Near 0 when all bits were replaced."""
    counts = np.array([np.bincount(part.ravel(), minlength=256) for part in np.array_split(channel, BANDS)])
    counts = np.vstack([counts.sum(axis=0), counts]).astype(np.float64)
    even, odd = counts[:, ::2], counts[:, 1::2]
    enough = (even + odd) >= 10
    unequal = np.where(enough, (even - odd) ** 2 / np.maximum(even + odd, 1), 0).sum(axis=1)
    return np.log10(1 + unequal / np.maximum(enough.sum(axis=1), 1))


def measure(values: np.ndarray) -> np.ndarray:
    """The values that the picture model looks at, in the order of NAMES."""
    channels = [_some_rows(values[:, :, i]) for i in range(values.shape[2])]
    result, wholes = [], []
    for method in (rs_analysis, sample_pairs, weighted_stego):
        shares = np.array([method(channel) for channel in channels])
        bands = np.sort(shares[:, 1:].mean(axis=0))
        wholes.append(shares[:, 0].mean())
        result += [wholes[-1], shares[:, 0].max(), bands[-1], bands[0], bands[-2]]
    uneven = np.array([evenness(channel) for channel in channels])
    bands = uneven[:, 1:].mean(axis=0)
    result += [uneven[:, 0].mean(), uneven[:, 0].min(), bands.min(), bands.max()]

    steps = [np.abs(np.diff(channel.astype(np.int16), axis=1)) for channel in channels]
    result += [
        np.ptp(wholes),
        np.mean([step.mean() for step in steps]),
        np.mean([(step == 0).mean() for step in steps]),
        np.mean([((channel == 0) | (channel == 255)).mean() for channel in channels]),
        np.mean([(np.bincount(channel.ravel(), minlength=256) > 0).mean() for channel in channels]),
        len(channels),
        np.log10(values.shape[0] * values.shape[1]),
        np.mean([(channel & 1).mean() for channel in channels]),
    ]
    return np.array(result, dtype=np.float32)
