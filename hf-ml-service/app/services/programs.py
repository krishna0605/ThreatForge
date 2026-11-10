"""Rates a Windows program with the model that was trained on EMBER 2018."""
from typing import Any

from app.features.programs import read_program, to_vector
from app.ml.forest import Forest
from app.ml.scale import label_of, score_of
from app.services.reasons import reasons_for

MODEL = 'programs'


def rate_program(data: bytes, model: Forest, limits: dict[str, float]) -> dict[str, Any]:
    program = read_program(data)
    if program is None:
        return {'error': 'Not a Windows program'}
    rating, moved = model.explain(to_vector(program))
    score = score_of(rating, limits)
    label = label_of(score)
    return {
        'score': score,
        'label': label,
        'reasons': reasons_for(program, moved) if label != 'safe' else [],
        'features': {
            'size': program['general']['size'],
            'sections': len(program['section']['sections']),
            'libraries': len(program['imports']),
            'functions': sum(map(len, program['imports'].values())),
            'signed': bool(program['datadirectories'][4]['size']),
        },
    }
