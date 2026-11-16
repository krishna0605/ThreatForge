"""Trains the network model on CICIDS2017: a week of recorded traffic with labelled attacks.

    python -m training.connections prepare <folder with the .csv files> <work folder>
    python -m training.connections train <work folder>

The data set does not say who talked to whom, so the model rates single connections. The service
counts how many an address made and finds the pattern, see app/features/traffic.py. The model only
says how similar the connections are to recorded attacks. It uses values that can also be measured
in an uploaded capture, and never the port: every attack in the data went to one known port.
"""
import csv
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from app.features.traffic import FEATURE_SET, NAMES, values_of
from training.judge import THREADS, area_under, limits_from, share_found

COLUMNS = ['Flow Duration', 'Total Fwd Packets', 'Total Backward Packets', 'Total Length of Fwd Packets',
           'Total Length of Bwd Packets', 'Fwd Packet Length Max', 'Bwd Packet Length Max', 'Flow IAT Max']
# Connections that led to nothing are left out, so there are no port scans here: those are counted.
KINDS = {
    'BENIGN': 'ordinary', 'DDoS': 'flood', 'DoS Hulk': 'flood', 'DoS GoldenEye': 'flood',
    'DoS Slowhttptest': 'flood', 'DoS slowloris': 'flood', 'FTP-Patator': 'password guessing', 'SSH-Patator': 'password guessing',
}
FALSE_ALARMS = {'suspicious': 0.02, 'malicious': 0.005}
SETTINGS = {
    'objective': 'binary', 'learning_rate': 0.1, 'num_leaves': 63, 'min_data_in_leaf': 100, 'feature_fraction': 0.8,
    'bagging_fraction': 0.8, 'bagging_freq': 1, 'lambda_l2': 1.0, 'verbosity': -1, 'seed': 1, 'num_threads': THREADS,
}
ROUNDS = 200


def _read(path: Path):
    with path.open(encoding='latin-1', newline='') as file:
        lines = csv.reader(file)
        head = [name.strip() for name in next(lines)]
        places, label = [head.index(name) for name in COLUMNS], head.index('Label')
        chosen = [line for line in lines if len(line) > label and line[label] in KINDS]
    return np.array([[float(line[place]) for place in places] for line in chosen]), np.array([line[label] for line in chosen])


def prepare(source: Path, work: Path):
    files = sorted(source.glob('*.csv'))
    with Pool(len(files)) as pool:
        parts = pool.map(_read, files)
    raw, label = np.concatenate([part[0] for part in parts]), np.concatenate([part[1] for part in parts])
    raw = np.maximum(raw, 0)
    raw[:, [0, 7]] /= 1e6
    # The recorder counted the six bytes that fill up a short packet as content.
    for content, largest in ((3, 5), (4, 6)):
        raw[raw[:, largest] <= 6, content] = 0
        raw[raw[:, largest] <= 6, largest] = 0
    talked = raw[:, 3] + raw[:, 4] > 0
    # The same connection often appears thousands of times, so keep it once with a number.
    kinds, kind = np.unique(label[talked], return_inverse=True)
    single, times = np.unique(np.concatenate([raw[talked], kind[:, None]], axis=1), axis=0, return_counts=True)
    np.savez(work / 'connections-data.npz', raw=single[:, :-1], label=kinds[single[:, -1].astype(int)], times=times)
    print(f'{talked.sum():,} connections with content, {len(single):,} different ones')


def _at_other_speeds(raw: np.ndarray, factor) -> np.ndarray:
    """The same connections on a slower or faster network."""
    changed = raw.copy()
    changed[:, [0, 7]] *= np.reshape(factor, (-1, 1))
    return values_of(*changed.T)


def train(work: Path):
    import lightgbm as lgb

    from training.export import save

    with np.load(work / 'connections-data.npz') as file:
        raw, label, times = file['raw'], file['label'], file['times']
    y, chance = (label != 'BENIGN').astype(np.int8), np.random.default_rng(1)
    part = chance.random(len(y))
    learn, choose, test = part < 0.6, (part >= 0.6) & (part < 0.8), part >= 0.8
    names = [kind for kind in KINDS if kind != 'BENIGN']

    def fit(rows):
        # Every attack counts as much as the others, however often it was recorded.
        weight = times.astype(np.float64)
        for name in np.unique(label[rows & (y == 1)]):
            chosen = label == name
            weight[chosen] *= times[rows & (y == 0)].sum() / len(KINDS) / times[rows & chosen].sum()
        # The laboratory had one speed. Other networks are slower or faster, so each speed is learned.
        x = np.concatenate([_at_other_speeds(raw[rows], 10 ** chance.uniform(-1.5, 1.5, rows.sum())) for _ in range(2)])
        return lgb.train(SETTINGS, lgb.Dataset(x, np.tile(y[rows], 2), weight=np.tile(weight[rows], 2), feature_name=NAMES), ROUNDS)

    def rated(model, rows, factor=1.0):
        """One rating for every recorded connection, also for the ones that look the same."""
        return np.repeat(model.predict(_at_other_speeds(raw[rows], factor), raw_score=True), times[rows])

    def limits_of(model):
        return limits_from(rated(model, choose), np.repeat(y[choose], times[choose]), FALSE_ALARMS)

    booster = fit(learn)
    save(booster, FEATURE_SET, work / 'connections.npz', _at_other_speeds(raw[test][:2000], 1.0))
    limits, truth = limits_of(booster), np.repeat(y[test], times[test])
    judged = rated(booster, test)
    result = {
        'learned_from': int(times[learn].sum()), 'judged_on': int(times[test].sum()), 'values': len(NAMES),
        'auc': area_under(judged, truth), 'limits': limits,
        'with_these_limits': {limit: {
            'false_alarms': share_found(judged[truth == 0], limits[limit]),
            **{kind: share_found(rated(booster, test & (label == kind)), limits[limit]) for kind in names},
        } for limit in FALSE_ALARMS},
        'at_other_speeds': {str(factor): {
            'false_alarms': share_found(rated(booster, test & (y == 0), factor), limits['suspicious']),
            'found': share_found(rated(booster, test & (y == 1), factor), limits['suspicious']),
        } for factor in (0.1, 10)},
    }
    result['found_without_ever_seeing_it'] = {}
    for kind in names:
        other = fit(learn & (label != kind))
        result['found_without_ever_seeing_it'][kind] = share_found(rated(other, test & (label == kind)), limits_of(other)['suspicious'])
    (work / 'connections.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    command, *folders = sys.argv[1:]
    {'prepare': prepare, 'train': train}[command](*map(Path, folders))
