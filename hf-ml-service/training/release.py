"""Puts a trained model into the service, together with what was measured about it.

    python -m training.release <work folder> <programs|pictures|connections> <version>
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

from app.ml.forest import Forest

MODELS = Path(__file__).resolve().parent.parent / 'app' / 'ml' / 'models'
ABOUT = {
    'programs': ('Rates Windows programs by their structure', 'EMBER 2018'),
    'pictures': ('Finds data hidden in the lowest bits of pictures', 'BOSSbase 1.01 and ALASKA2'),
    'connections': ('Compares network connections with recorded attacks', 'CICIDS2017'),
}


def release(work: Path, name: str, version: str):
    result = json.loads((work / f'{name}.json').read_text(encoding='utf-8'))
    content = (work / f'{name}.npz').read_bytes()
    target = MODELS / f'{name}.npz'
    shutil.copyfile(work / f'{name}.npz', target)
    forest = Forest.load(target)
    registry = MODELS / 'model_registry.json'
    manifest = json.loads(registry.read_text(encoding='utf-8'))
    description, data = ABOUT[name]
    manifest['models'][name] = {
        'filename': target.name, 'format': 'tables', 'algorithm': 'GradientBoostedTrees', 'version': version,
        'sha256': hashlib.sha256(content).hexdigest(), 'size_bytes': len(content),
        'feature_set': forest.feature_set, 'feature_count': forest.features, 'limits': result.pop('limits'),
        'trained_on': data, 'metrics': result, 'description': description, 'active': True, 'required': True,
    }
    registry.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    release(Path(sys.argv[1]), *sys.argv[2:])
