"""Rates a network capture: which attacks it shows, who made them, and what else is in it."""
import math
import re
from collections import Counter
from typing import Any

import numpy as np

from app.features.captures import PROTOCOLS, Packets, read_capture
from app.features.traffic import Connections, connections_in, patterns_in, values_in
from app.ml.forest import Forest
from app.ml.scale import label_of

MODEL = 'connections'
# A pattern counts fully when the model also finds most of its connections similar to an attack.
CONFIRMED, UNCONFIRMED, UNUSUAL_NAMES = 90, 60, 50
MOST_NAMES = 50


def rate_capture(data: bytes, model: Forest, limits: dict[str, float]) -> dict[str, Any]:
    packets = read_capture(data)
    if packets is None:
        return {'error': 'No packets parsed from PCAP', 'packet_count': 0}
    connections = connections_in(packets)
    attack_like = model.rate_many(values_in(connections)) >= limits['suspicious']
    patterns = patterns_in(packets, connections, attack_like)
    names = Counter(packets.questions.values())
    unusual = sorted(name for name in names if looks_random(name))

    score = max([0, *(CONFIRMED if one['attack_like'] is None or one['attack_like'] >= 0.5 else UNCONFIRMED for one in patterns)])
    if len(unusual) >= 3:
        score = max(score, UNUSUAL_NAMES)
    return {
        'score': score, 'label': label_of(score), 'is_anomalous': score >= UNUSUAL_NAMES, 'patterns': patterns,
        **_summary(packets, connections),
        'dns_queries': [name for name, _ in names.most_common(MOST_NAMES)], 'suspicious_dns': unusual[:MOST_NAMES],
    }


def _summary(packets: Packets, connections: Connections) -> dict[str, Any]:
    protocols = Counter()
    for number, count in zip(*np.unique(packets.protocol, return_counts=True)):
        protocols[PROTOCOLS.get(int(number), f'IP-{number}' if number >= 0 else 'unknown')] += int(count)
    ports, times = np.unique(connections.port[connections.port > 0], return_counts=True)
    time = packets.time[packets.time > 0]
    return {
        'packet_count': len(packets),
        'seconds': round(float(np.ptp(time)), 1) if len(time) else 0.0,
        'avg_packet_size': round(float(packets.length.mean()), 2),
        'unique_flows': len(connections),
        'protocols': dict(protocols.most_common(10)),
        'top_dst_ports': {str(ports[i]): int(times[i]) for i in np.argsort(-times, kind='stable')[:10]},
        'top_src_ips': _busiest(packets.addresses, packets.source),
        'top_dst_ips': _busiest(packets.addresses, packets.target),
    }


def _busiest(addresses: list[str], numbers: np.ndarray) -> dict[str, int]:
    count = np.bincount(numbers[numbers >= 0], minlength=len(addresses))
    return {addresses[i]: int(count[i]) for i in np.argsort(-count, kind='stable')[:10] if count[i]}


def looks_random(name: str) -> bool:
    """Malware often makes up website names, such as xk2vq9wz7tplm4.com. People pick names they can say."""
    parts = name.lower().rstrip('.').split('.')
    word = parts[-2] if len(parts) > 1 else ''
    if len(word) < 12 or word.startswith('xn--') or '-' in word:
        return False
    spread = -sum(count / len(word) * math.log2(count / len(word)) for count in Counter(word).values())
    vowels = sum(letter in 'aeiouy' for letter in word) / len(word)
    switches = len(re.findall(r'[a-z](?=\d)|\d(?=[a-z])', word))
    return spread >= 3.0 and (vowels < 0.2 or switches >= 4)
