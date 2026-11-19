"""Trains the picture model: photos once as they are, and once with data hidden in the lowest bits.

    python -m training.pictures prepare <folder with bossbase/ and alaska2/> <work folder>
    python -m training.pictures train <work folder>

BOSSbase holds 10,000 grey photos straight from cameras, ALASKA2 colour photos. Each one is also
changed the way people change pictures, so that ordinary editing does not look like hidden data.
"""
import io
import json
import os
import sys
import time
import zipfile
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance

from app.features.pictures import FEATURE_SET, NAMES, measure
from training.judge import THREADS, area_under, limits_from, share_found

GREY, COLOUR = 'bossbase/BOSSbase_1.01.zip', 'alaska2/alaska2-image-steganalysis.zip'
COLOUR_PHOTOS, GRAPHICS = 5000, 3000
FALSE_ALARMS = {'suspicious': 0.01, 'malicious': 0.001}
SETTINGS = {
    'objective': 'binary', 'learning_rate': 0.05, 'num_leaves': 31, 'min_data_in_leaf': 40, 'feature_fraction': 0.6,
    'bagging_fraction': 0.8, 'bagging_freq': 1, 'lambda_l2': 1.0, 'verbosity': -1, 'seed': 1, 'num_threads': THREADS,
}
ROUNDS = 400


def _changed(picture: Image.Image, chance: np.random.Generator) -> Image.Image:
    """One of the things that people do to pictures before they send them."""
    way = chance.integers(8)
    if way == 1:
        factor = chance.uniform(0.3, 0.9)
        return picture.resize([max(48, int(side * factor)) for side in picture.size], Image.Resampling.LANCZOS)
    if way == 2:
        factor = chance.uniform(1.1, 2)
        return picture.resize([int(side * factor) for side in picture.size], Image.Resampling.BICUBIC)
    if way in (3, 4):
        saved = io.BytesIO()
        picture.save(saved, 'JPEG', quality=int(chance.integers(55, 98)))
        return Image.open(io.BytesIO(saved.getvalue()))
    if way == 5:
        return ImageEnhance.Contrast(picture).enhance(chance.uniform(0.6, 1.6))
    if way == 6:
        return ImageEnhance.Brightness(picture).enhance(chance.uniform(0.6, 1.5))
    if way == 7:
        width, height = (int(side * chance.uniform(0.5, 0.95)) for side in picture.size)
        left, top = chance.integers(0, picture.width - width), chance.integers(0, picture.height - height)
        return picture.crop((left, top, left + width, top + height))
    return picture


def _graphic(chance: np.random.Generator) -> Image.Image:
    """Something like a screenshot, a chart or a logo: flat areas, sharp edges, smooth shading."""
    width, height = (int(side) for side in chance.integers(64, 900, 2))
    ground = np.zeros((height, width, 3)) + chance.integers(0, 256, 3)
    if chance.random() < 0.6:
        ramp = np.linspace(0, 1, width)[None, :, None] * chance.uniform(-90, 90, 3) \
            + np.linspace(0, 1, height)[:, None, None] * chance.uniform(-90, 90, 3)
        ground = ground + ramp
    if chance.random() < 0.3:
        ground = ground + chance.normal(0, chance.uniform(0.5, 6), ground.shape)
    picture = Image.fromarray(np.clip(ground, 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(picture)
    for _ in range(chance.integers(3, 60)):
        x, y = chance.integers(0, width), chance.integers(0, height)
        colour = tuple(int(part) for part in chance.integers(0, 256, 3))
        if chance.random() < 0.5:
            draw.text((x, y), ''.join(chr(c) for c in chance.integers(65, 122, chance.integers(3, 40))), fill=colour)
        else:
            draw.rounded_rectangle((x, y, x + chance.integers(4, 260), y + chance.integers(2, 120)), radius=4, fill=colour)
    return picture


def hide(values: np.ndarray, share: float, order: str, chance: np.random.Generator) -> np.ndarray:
    """Replaces this share of the lowest bits with a message, which looks random like any packed data."""
    hidden = values.copy()
    if order == 'one channel':
        target = hidden[:, :, -1]
        hidden[:, :, -1] = hide(target[:, :, None], share, 'spread', chance)[:, :, 0]
        return hidden
    flat = hidden.reshape(-1)
    count = int(share * len(flat))
    if order == 'from the start':
        places = np.arange(count)
    elif order == 'every few':
        places = np.arange(0, len(flat), max(int(1 / max(share, 0.02)), 1))
    else:
        places = chance.choice(len(flat), count, replace=False)
    flat[places] = (flat[places] & 0xFE) | chance.integers(0, 2, len(places), dtype=np.uint8)
    return hidden


ORDERS = ('from the start', 'spread', 'every few', 'one channel')


def _measure_some(job):
    source, archive, names, seed = job
    chance = np.random.default_rng(seed)
    rows, labels, shares, photos = [], [], [], []
    opened = zipfile.ZipFile(Path(source) / archive) if archive else None
    for name in names:
        for _ in range(2):
            picture = Image.open(io.BytesIO(opened.read(name))) if opened else _graphic(chance)
            values = np.asarray(_changed(picture, chance))
            values = values[:, :, None] if values.ndim == 2 else values[:, :, :3]
            share = float(chance.uniform(0.02, 1) if chance.random() < 0.5 else chance.uniform(0.02, 0.3))
            order = ORDERS[chance.integers(4 if values.shape[2] == 3 else 3)]
            for label, seen in ((0, values), (1, hide(values, share, order, chance))):
                rows.append(measure(seen))
                labels.append(label)
                shares.append(share / 3 if order == 'one channel' else share)
                photos.append(hash_of(name))
    return np.array(rows), np.array(labels, np.int8), np.array(shares, np.float32), np.array(photos, np.int64)


def hash_of(name) -> int:
    """All variants of one photo stay on the same side when the photos are divided."""
    from zlib import crc32
    return crc32(str(name).encode()) % 100


def prepare(source: Path, work: Path):
    started = time.time()
    work.mkdir(parents=True, exist_ok=True)
    grey = [name for name in zipfile.ZipFile(source / GREY).namelist() if name.endswith('.pgm')]
    colour = [name for name in zipfile.ZipFile(source / COLOUR).namelist() if name.startswith('Cover/') and name.endswith('.jpg')]
    colour = colour[::max(len(colour) // COLOUR_PHOTOS, 1)][:COLOUR_PHOTOS]
    jobs = []
    for archive, names in ((GREY, grey), (COLOUR, colour), (None, [f'graphic {i}' for i in range(GRAPHICS)])):
        jobs += [(str(source), archive, names[i:i + 50], len(jobs) + i) for i in range(0, len(names), 50)]
    with Pool(min(os.cpu_count() or 1, 18)) as pool:
        # One after the other, so a mistake stops the run at once and not at its end.
        parts = list(pool.imap(_measure_some, jobs))
    x, y, share, photo = (np.concatenate(column) for column in zip(*parts))
    np.savez(work / 'pictures-data.npz', x=x, y=y, share=share, photo=photo)
    print(f'{len(y):,} pictures in {time.time() - started:.0f} seconds')


def train(work: Path):
    import lightgbm as lgb

    from training.export import save

    with np.load(work / 'pictures-data.npz') as file:
        x, y, share, photo = file['x'], file['y'], file['share'], file['photo']
    learn, choose, test = photo < 70, (photo >= 70) & (photo < 85), photo >= 85
    booster = lgb.train(SETTINGS, lgb.Dataset(x[learn], y[learn], feature_name=NAMES), ROUNDS)
    save(booster, FEATURE_SET, work / 'pictures.npz', x[test][:2000])
    limits = limits_from(booster.predict(x[choose], raw_score=True), y[choose], FALSE_ALARMS)
    judged, truth, hidden = booster.predict(x[test], raw_score=True), y[test], share[test]
    result = {
        'learned_from': int(learn.sum()), 'judged_on': int(test.sum()), 'values': len(NAMES),
        'auc': area_under(judged, truth), 'limits': limits,
        'with_these_limits': {name: {
            'false_alarms': share_found(judged[truth == 0], limits[name]),
            **{f'found_when_{int(low * 100)}_to_{int(high * 100)}_percent_is_used':
               share_found(judged[(truth == 1) & (hidden >= low) & (hidden < high)], limits[name])
               for low, high in ((0, 0.05), (0.05, 0.1), (0.1, 0.2), (0.2, 0.5), (0.5, 1.01))},
            'found_from_20_percent': share_found(judged[(truth == 1) & (hidden >= 0.2)], limits[name]),
        } for name in FALSE_ALARMS},
    }
    (work / 'pictures.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    command, *folders = sys.argv[1:]
    {'prepare': prepare, 'train': train}[command](*map(Path, folders))
