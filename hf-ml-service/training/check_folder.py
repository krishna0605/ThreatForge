"""Rates ordinary programs from a folder, to see how often the model is wrong about them.

    python -m training.check_folder <model file> <result.json of the training> <folder> [folder...]
"""
import json
import os
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.ml.forest import Forest
from app.services.programs import rate_program

ENDINGS = ('.exe', '.dll', '.sys', '.ocx')
LARGEST = 50 * 1024 * 1024


def programs_in(folder: str, most: int) -> list[str]:
    found = []
    for place, _, names in os.walk(folder):
        found += [os.path.join(place, name) for name in names if name.lower().endswith(ENDINGS)]
    return random.Random(1).sample(found, min(most, len(found)))


def main(model_file: str, result_file: str, *folders: str, most: int = 600):
    model, limits = Forest.load(model_file), json.loads(Path(result_file).read_text(encoding='utf-8'))['limits']

    def rate(path):
        try:
            data = Path(path).read_bytes()
        except OSError:
            return None
        if len(data) > LARGEST:
            return None
        started = time.perf_counter()
        result = rate_program(data, model, limits)
        return None if 'error' in result else (path, time.perf_counter() - started, result)

    for folder in folders:
        with ThreadPoolExecutor(12) as pool:
            rated = [one for one in pool.map(rate, programs_in(folder, most)) if one]
        flagged = [one for one in rated if one[2]['label'] != 'safe']
        malicious = [one for one in flagged if one[2]['label'] == 'malicious']
        print(f'{folder}: {len(rated)} programs, {len(flagged)} suspicious or worse ({len(flagged) / max(len(rated), 1):.1%}), '
              f'{len(malicious)} malicious ({len(malicious) / max(len(rated), 1):.1%})')
        for path, _, result in sorted(flagged, key=lambda one: -one[2]['score'])[:12]:
            print('  ', result['score'], path[len(folder):][-70:], '|', '; '.join(result['reasons'])[:200])


if __name__ == '__main__':
    main(*sys.argv[1:])
