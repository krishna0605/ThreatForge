"""Trains the program model on EMBER 2018: measurements of 800,000 labelled Windows programs.

    python -m training.programs prepare <folder with the .jsonl files> <work folder>
    python -m training.programs train <work folder>
    python -m training.programs judge <work folder>

EMBER holds no programs, only what was measured in them. The model learns from everything seen
before October 2018, picks its limits on October, and is judged on November and December.
"""
import json
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from app.features.programs import FEATURE_SET, NAMES, to_vector
from app.ml.forest import Forest
from training.judge import THREADS, area_under, limit_for, limits_from, share_found

FILES = [f'train_features_{number}.jsonl' for number in range(6)] + ['test_features.jsonl']
PIECE = 24 * 1024 * 1024
FALSE_ALARMS = {'suspicious': 0.01, 'malicious': 0.001}
SETTINGS = {
    'objective': 'binary', 'learning_rate': 0.05, 'num_leaves': 127, 'max_depth': 18, 'min_data_in_leaf': 60,
    'feature_fraction': 0.4, 'bagging_fraction': 0.7, 'bagging_freq': 1, 'lambda_l2': 2.0, 'max_bin': 127,
    'metric': 'auc', 'verbosity': -1, 'seed': 1, 'num_threads': THREADS, 'force_col_wise': True,
}
ROUNDS = 1200


def _lines(path: str, start: int) -> list[bytes]:
    """The lines that begin inside this piece of the file."""
    with open(path, 'rb', buffering=0) as file:
        file.seek(max(start - 1, 0))
        block = file.read(PIECE + 1 if start else PIECE)
        if not block.endswith(b'\n'):
            rest = b''
            while b'\n' not in rest:
                more = file.read(256 * 1024)
                if not more:
                    break
                rest += more
            block += rest.split(b'\n', 1)[0]
    lines = block.split(b'\n')
    return [line for line in (lines[1:] if start else lines) if line]


def _read_piece(job):
    path, start, part = job
    rows, labels, months = [], [], []
    for line in _lines(path, start):
        record = json.loads(line)
        if record['label'] < 0:
            continue
        rows.append(to_vector(record))
        labels.append(record['label'])
        months.append(int(record['appeared'].replace('-', '')))
    count = len(labels)
    np.savez(part, x=np.array(rows, dtype=np.float32).reshape(count, len(NAMES)),
             y=np.array(labels, dtype=np.int8), month=np.array(months, dtype=np.int32))
    return part, count


def prepare(source: Path, work: Path):
    started = time.time()
    work.mkdir(parents=True, exist_ok=True)
    jobs = []
    for name in FILES:
        for start in range(0, os.path.getsize(source / name), PIECE):
            jobs.append((str(source / name), start, str(work / f'part-{len(jobs):04}.npz')))
    with Pool(min(os.cpu_count() or 1, 16)) as pool:
        parts = pool.map(_read_piece, jobs, chunksize=1)
    total = sum(count for _, count in parts)
    x = np.lib.format.open_memmap(work / 'x.npy', mode='w+', dtype=np.float32, shape=(total, len(NAMES)))
    y, month, at = np.zeros(total, dtype=np.int8), np.zeros(total, dtype=np.int32), 0
    for part, count in parts:
        with np.load(part) as file:
            x[at:at + count], y[at:at + count], month[at:at + count] = file['x'], file['y'], file['month']
        os.remove(part)
        at += count
    x.flush()
    np.savez(work / 'labels.npz', y=y, month=month)
    print(f'{total:,} programs, {int(y.sum()):,} of them malware, in {time.time() - started:.0f} seconds')


def _open(work: Path):
    """The measurements, and which of them are for learning, for choosing limits and for judging."""
    with np.load(work / 'labels.npz') as file:
        y, month = file['y'], file['month']
    return np.load(work / 'x.npy', mmap_mode='r'), y, month < 201810, month == 201810, month > 201810


def train(work: Path):
    import lightgbm as lgb

    from training.export import save

    started = time.time()
    x, y, learn, _, test = _open(work)
    print(f'learns from {learn.sum():,}', flush=True)
    data = lgb.Dataset(x[learn], y[learn], feature_name=NAMES, params=SETTINGS, free_raw_data=True).construct()
    booster = lgb.train(SETTINGS, data, ROUNDS)
    save(booster, FEATURE_SET, work / 'programs.npz', np.array(x[np.flatnonzero(test)[:2000]]))
    print(f'trained after {time.time() - started:.0f} seconds', flush=True)


def _rate_piece(job):
    work, start, end = job
    return Forest.load(work / 'programs.npz').rate_many(np.array(np.load(work / 'x.npy', mmap_mode='r')[start:end]), 1024)


def judge(work: Path):
    """Rates everything after September with the saved model, exactly as the service does."""
    x, y, learn, choose, test = _open(work)
    first = int(np.flatnonzero(~learn)[0])
    jobs = [(work, start, min(start + 4096, len(y))) for start in range(first, len(y), 4096)]
    with Pool(min(os.cpu_count() or 1, 16)) as pool:
        ratings = np.concatenate([np.zeros(first), *pool.map(_rate_piece, jobs, chunksize=1)])
    limits = limits_from(ratings[choose], y[choose], FALSE_ALARMS)
    judged, truth = ratings[test], y[test]
    forest = Forest.load(work / 'programs.npz')
    result = {
        'learned_from': int(learn.sum()), 'judged_on': int(test.sum()), 'values': len(NAMES), 'trees': len(forest.roots),
        'nodes': len(forest.value), 'size_kb': round((work / 'programs.npz').stat().st_size / 1024),
        'auc': area_under(judged, truth), 'limits': limits,
        'with_these_limits': {name: {
            'found': share_found(judged[truth == 1], limits[name]),
            'false_alarms': share_found(judged[truth == 0], limits[name]),
        } for name in FALSE_ALARMS},
        'found_at_false_alarms': {str(share): share_found(judged[truth == 1], limit_for(judged[truth == 0], share))
                                  for share in (0.001, 0.005, 0.01, 0.02)},
    }
    (work / 'programs.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    command, *folders = sys.argv[1:]
    {'prepare': prepare, 'train': train, 'judge': judge}[command](*map(Path, folders))
