"""Says whether a picture hides data, where, how much, and when that cannot be known."""
from typing import Any

import numpy as np

from app.features.pictures import NAMES, attached_to, measure, read_picture
from app.ml.forest import Forest
from app.ml.scale import SUSPICIOUS, label_of, score_of

MODEL = 'pictures'
# How telling it is when something follows after the end of a picture. Phones add previews and
# short videos to their photos, so those are only mentioned.
ATTACHED = {
    'Windows program': 95, 'Linux program': 95, 'zip archive': 75, '7-Zip archive': 75, 'RAR archive': 75, 'gzip archive': 75,
    'PDF document': 70, 'text': 60, 'unknown data': 60, 'picture': 0, 'video': 0, 'camera details': 0,
}
METHODS = {'RS analysis': 'rs_whole', 'sample pairs': 'pairs_whole', 'weighted stego': 'weighted_whole'}


def rate_picture(data: bytes, model: Forest, limits: dict[str, float]) -> dict[str, Any]:
    attached, picture = attached_to(data), read_picture(data)
    if 'error' in picture and not attached:
        return picture
    bits = _rate_bits(picture, model, limits)
    after = ATTACHED[attached['kind']] if attached else 0
    score = max(after, bits.get('score', 0))

    indicators = []
    if after:
        indicators.append(f"{_size(attached['size'])} follow after the end of the picture: {attached['kind']}")
    if bits.get('score', 0) >= SUSPICIOUS:
        indicators.append(f"About {bits['share']:.0%} of the lowest bits were replaced, room for {_size(bits['room'])}")
    return {
        'score': score, 'label': label_of(score), 'has_hidden_data': score >= SUSPICIOUS, 'confidence': round(score / 100, 3),
        'method': 'none' if score < SUSPICIOUS else 'attached' if after >= bits.get('score', 0) else 'lowest bits',
        'indicators': indicators, 'attached': attached, 'bits': bits,
        'features': {'format': picture.get('format'), 'dimensions': {'width': picture.get('width'), 'height': picture.get('height')}},
    }


def _rate_bits(picture: dict[str, Any], model: Forest, limits: dict[str, float]) -> dict[str, Any]:
    if 'values' not in picture:
        return {'checked': False, 'reason': picture.get('reason') or picture['error']}
    measured = measure(picture['values'])
    named = dict(zip(NAMES, measured.tolist()))
    methods = {method: round(min(max(named[name], 0), 1), 3) for method, name in METHODS.items()}
    share = float(np.median(list(methods.values())))
    return {
        'checked': True, 'score': score_of(model.rate(measured), limits), 'share': round(share, 3), 'methods': methods,
        'room': int(share * picture['values'].size / 8),
    }


def _size(count: int) -> str:
    return f'{count:,} bytes' if count < 1024 else f'{count / 1024:,.0f} KB' if count < 1024 ** 2 else f'{count / 1024 ** 2:,.1f} MB'
