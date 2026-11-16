"""Imitated attacks must be named with the right addresses, and ordinary traffic must stay clean."""
import numpy as np
import pytest

from app.features.captures import read_capture
from app.features.traffic import NAMES, connections_in, values_in
from app.services.inference import InferenceService
from app.services.model_registry import ModelRegistry
from app.services.traffic import MODEL, looks_random, rate_capture
from tests import traffic_samples as samples


def rate(events):
    return rate_capture(samples.pcap(events), InferenceService.load_model(MODEL), ModelRegistry.get_model_info(MODEL)['limits'])


@pytest.mark.parametrize('kind, number', [(kind, number) for kind, made in samples.ATTACKS.items() for number in range(len(made))])
def test_finds_every_imitated_attack(kind, number):
    result = rate(samples.ATTACKS[kind][number])
    assert {one['kind'] for one in result['patterns']} == {kind}
    # The recordings that the model learned from hold no attack on Remote Desktop.
    unknown = kind == 'password_guessing' and result['patterns'][0]['port'] == 3389
    assert result['label'] == ('suspicious' if unknown else 'malicious'), result['patterns']


def test_names_who_did_it():
    pattern, = rate(samples.browsing() + samples.port_scan())['patterns']
    assert (pattern['from'], pattern['to'], pattern['ports']) == ([samples.OUTSIDE], [samples.SERVER], 400)
    assert pattern['title'] == '203.0.113.66 tried 400 ports of 192.168.1.5'


def test_finds_an_attack_in_the_middle_of_ordinary_traffic():
    result = rate(samples.browsing() + [(at + 100, data) for at, data in samples.password_guessing()])
    assert [one['kind'] for one in result['patterns']] == ['password_guessing']


@pytest.mark.parametrize('events', [
    *(samples.browsing(seed=seed) for seed in range(2, 8)),
    # One long download, a few logins, a mail program that looks for mail every minute.
    samples.connection(0, samples.CLIENT, samples.SERVER, 50000, 443, [500, -20_000_000], delay=0.01),
    [event for n in range(5) for event in samples.connection(n * 30, samples.CLIENT, samples.SERVER, 50000 + n, 22, [40, -40, 1000, -1000, 200, -5000])],
    [event for n in range(60) for event in samples.connection(n * 60, samples.CLIENT, samples.SERVER, 50000 + n, 993, [300, -3000, 60, -200, 40, -60])],
    [event for n in range(500) for event in samples.question(n * 0.2, f'site{n}.example.com')],
], ids=lambda _: '')
def test_ordinary_traffic_is_clean(events):
    result = rate(events)
    assert (result['label'], result['patterns']) == ('safe', [])


def test_puts_packets_together_to_connections():
    twice = samples.connection(0, samples.CLIENT, samples.SERVER, 50000, 80, [300, -5000]) + samples.connection(9, samples.CLIENT, samples.SERVER, 50000, 80, [200])
    found = connections_in(read_capture(samples.pcap(twice)))
    assert len(found) == 2
    assert found.content_sent.tolist() == [300, 200] and found.content_received.tolist() == [5000, 0]
    assert found.port.tolist() == [80, 80] and found.largest_received.tolist() == [1460, 0]
    assert values_in(found).shape == (2, len(NAMES))


def test_knows_the_client_when_the_start_is_missing():
    later = samples.connection(0, samples.CLIENT, samples.SERVER, 50000, 80, [300, -5000])[4:]
    found = connections_in(read_capture(samples.pcap(later)))
    assert found.port.tolist() == [80] and found.content_received.tolist() == [5000]


def test_a_very_long_connection_is_counted_in_parts():
    beats = [(at, samples.packet(samples.CLIENT, samples.SERVER, 50000, 443, content=b'.')) for at in range(0, 600, 10)]
    found = connections_in(read_capture(samples.pcap(beats)))
    assert len(found) == 5 and (found.duration < 120).all() and found.sent.sum() == 60


def test_summary():
    result = rate(samples.browsing())
    assert result['packet_count'] > 1000 and result['protocols'].keys() == {'TCP', 'UDP'}
    assert result['top_dst_ports'].keys() == {'443', '53'}
    assert next(iter(result['top_dst_ips'])) == samples.CLIENT
    assert 'www.example.com' in result['dns_queries'] and result['suspicious_dns'] == []


@pytest.mark.parametrize('name, random', [
    ('xk2vq9wz7tplm4.com', True), ('qzjxkwvbnrtpld.net', True), ('a8f3k29dk1ls0q.example.a1b2c3d4e5f6g7.org', True),
    ('www.wikipedia.org', False), ('stackoverflow.com', False), ('d3ag4hukkh62yn.cloudfront.net', False), ('microsoftonline.com', False),
    ('xn--mnchen-3ya.de', False), ('localhost', False), ('', False),
])
def test_random_names(name, random):
    assert looks_random(name) is random


def test_many_random_names_are_suspicious():
    letters = np.random.default_rng(1)
    names = [''.join(letters.choice(list('bcdfghjklmnpqrstvwxz0123456789'), 16)) + '.com' for _ in range(12)]
    result = rate([event for n, name in enumerate(names) for event in samples.question(n, name)])
    assert result['label'] == 'suspicious' and len(result['suspicious_dns']) >= 10
