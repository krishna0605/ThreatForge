"""Pictures with hidden data must be found, and what cannot be checked must be said."""
import io
import struct

import numpy as np
import pytest
from PIL import Image

from app.features.pictures import attached_to, end_of, evenness, measure, rs_analysis, sample_pairs, weighted_stego
from app.services.inference import InferenceService
from app.services.model_registry import ModelRegistry
from app.services.pictures import MODEL, rate_picture

LETTER = b'This is a letter that nobody should see. ' * 30


def scene(width=420, height=300, colours=3, seed=1):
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


def hidden(values, share, seed=2):
    chance, flat = np.random.default_rng(seed), values.copy().reshape(-1)
    count = int(len(flat) * share)
    flat[:count] = (flat[:count] & 0xFE) | chance.integers(0, 2, count, dtype=np.uint8)
    return flat.reshape(values.shape)


def saved(values, kind='PNG', **options):
    file = io.BytesIO()
    Image.fromarray(values[:, :, 0] if values.shape[2] == 1 else values).save(file, kind, **options)
    return file.getvalue()


def rate(data):
    return rate_picture(data, InferenceService.load_model(MODEL), ModelRegistry.get_model_info(MODEL)['limits'])


@pytest.mark.parametrize('kind', ['PNG', 'BMP', 'TIFF'])
@pytest.mark.parametrize('share', [0.2, 0.5, 1])
def test_finds_data_in_the_lowest_bits(kind, share):
    result = rate(saved(hidden(scene(), share), kind))
    assert result['has_hidden_data'] and result['method'] == 'lowest bits'
    assert result['bits']['share'] == pytest.approx(share, abs=0.12)
    assert result['indicators'][0].startswith('About ')


@pytest.mark.parametrize('seed', range(1, 9))
def test_ordinary_pictures_are_clean(seed):
    result = rate(saved(scene(seed=seed, colours=1 if seed % 3 == 0 else 3)))
    assert result['label'] == 'safe' and result['indicators'] == [] and result['bits']['checked']


@pytest.mark.parametrize('method', [rs_analysis, sample_pairs, weighted_stego])
@pytest.mark.parametrize('share', [0, 0.3, 0.7])
def test_each_method_estimates_the_share(method, share):
    values = scene(800, 600, 1)[:, :, 0]
    chance = np.random.default_rng(3)
    chosen = chance.random(values.shape) < share
    changed = np.where(chosen, (values & 0xFE) | chance.integers(0, 2, values.shape, dtype=np.uint8), values).astype(np.uint8)
    assert method(changed)[0] == pytest.approx(share, abs=0.08)


def test_all_bits_replaced_makes_pairs_even():
    # Two values that differ only in their lowest bit then appear equally often.
    contrast = (scene(800, 600, 1) // 3 * 3)[:, :, 0]
    assert evenness(hidden(contrast, 1))[0] < 0.5 < 2 < evenness(contrast)[0]


def test_reads_every_size():
    for size in ((32, 32), (33, 47), (3000, 40), (40, 3000), (1900, 1300)):
        assert np.isfinite(measure(scene(*size))).all()


@pytest.mark.parametrize('kind', ['PNG', 'JPEG', 'GIF', 'BMP', 'WEBP'])
def test_finds_what_follows_after_the_end(kind):
    data = saved(scene(), kind)
    assert end_of(data) == len(data) and attached_to(data) is None
    for extra, name in ((b'PK\x03\x04' + bytes(range(256)) * 4, 'zip archive'), (b'MZ' + bytes(300), 'Windows program'), (LETTER, 'text')):
        assert attached_to(data + extra) == {'kind': name, 'size': len(extra), 'at': len(data)}
        result = rate(data + extra)
        assert result['has_hidden_data'] and result['method'] == 'attached' and name in result['indicators'][0]


@pytest.mark.parametrize('extra', [b'\0' * 500, b'\r\n', b'\xff\xd8\xff\xe0' + bytes(50) + b'\x01\x02\x03', struct.pack('>I', 24) + b'ftypmp42' + b'\x01' * 90])
def test_what_phones_add_is_not_suspicious(extra):
    assert not rate(saved(scene(), 'JPEG') + extra)['has_hidden_data']


@pytest.mark.parametrize('kind', ['JPEG', 'GIF', 'WEBP'])
def test_says_what_cannot_be_checked(kind):
    result = rate(saved(scene(), kind))
    assert result['label'] == 'safe' and result['bits']['checked'] is False and result['bits']['reason']


def test_a_preview_inside_a_photo_is_not_its_end():
    photo, preview = saved(scene(), 'JPEG'), saved(scene(80, 60), 'JPEG')
    inside = photo[:2] + b'\xff\xe1' + struct.pack('>H', len(preview) + 2) + preview + photo[2:]
    assert end_of(inside) == len(inside)


def test_damaged_pictures():
    whole = saved(scene(120, 90))
    for data in (b'', b'not a picture', whole[:40], whole[:len(whole) // 2]):
        assert rate(data).get('error') == 'This picture could not be read'
    for kind in ('PNG', 'JPEG', 'GIF', 'WEBP', 'BMP'):
        data = saved(scene(60, 40), kind)
        for end in range(0, len(data), 7):
            attached_to(data[:end])
