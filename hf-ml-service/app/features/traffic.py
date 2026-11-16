"""Puts packets together to connections and looks for patterns that attacks leave behind.

Counting finds the patterns: one address that tries many ports, opens hundreds of connections in
seconds or signs in again and again. For connections with content, a model trained on CICIDS2017
then says how similar they are to recorded attacks.
"""
from dataclasses import dataclass
from typing import Any

import numpy as np

from app.features.captures import ACK, FIN, ICMP, ICMP6, PROTOCOLS, RST, SYN, TCP, UDP, Packets

FEATURE_SET = 'connections-1'
NAMES = [
    'duration', 'packets_sent', 'packets_received', 'content_sent', 'content_received', 'largest_sent', 'largest_received',
    'average_sent', 'average_received', 'average_gap', 'longest_gap', 'packets_per_second', 'content_per_second', 'answer_share',
]

# Traffic recorders of this kind end a connection after two minutes and start a new one.
LONGEST = 120.0
LARGEST_PACKET = 1460

LOGINS = {
    21: 'FTP', 22: 'SSH', 23: 'Telnet', 25: 'SMTP', 110: 'POP3', 139: 'Windows shares', 143: 'IMAP', 389: 'LDAP',
    445: 'Windows shares', 587: 'SMTP', 993: 'IMAP', 995: 'POP3', 1433: 'SQL Server', 3306: 'MySQL', 3389: 'Remote Desktop',
    5432: 'PostgreSQL', 5900: 'VNC', 5985: 'Windows remote management',
}


@dataclass
class Connections:
    """One entry per connection. The client is the side that started it."""
    client: np.ndarray
    server: np.ndarray
    port: np.ndarray
    protocol: np.ndarray
    start: np.ndarray
    duration: np.ndarray
    sent: np.ndarray
    received: np.ndarray
    content_sent: np.ndarray
    content_received: np.ndarray
    largest_sent: np.ndarray
    largest_received: np.ndarray
    longest_gap: np.ndarray

    def __len__(self) -> int:
        return len(self.client)


def connections_in(packets: Packets) -> Connections:
    known = np.flatnonzero(packets.protocol >= 0)
    protocol = packets.protocol[known].astype(np.int64)
    source = packets.source[known].astype(np.int64) << 16 | np.maximum(packets.source_port[known], 0)
    target = packets.target[known].astype(np.int64) << 16 | np.maximum(packets.target_port[known], 0)
    time, flags, content = packets.time[known], packets.flags[known], packets.content[known]

    ends, place = np.unique(np.concatenate([source, target]), return_inverse=True)
    one, two = place.reshape(2, -1)
    _, talk = np.unique((np.minimum(one, two) * len(ends) + np.maximum(one, two)) * 256 + protocol, return_inverse=True)

    order = np.lexsort((time, talk))
    source, target, protocol, talk = source[order], target[order], protocol[order], talk[order]
    time, flags, content = time[order], flags[order], content[order]
    first = _where_connections_start(talk, time, flags)
    number = np.cumsum(first) - 1
    at = np.flatnonzero(first)

    # The side that asks for a connection is the client. Without that packet, the lower port is the service.
    asks, answers = (flags[at] & (SYN | ACK)) == SYN, (flags[at] & (SYN | ACK)) == (SYN | ACK)
    lower_first = (source[at] & 0xFFFF) < (target[at] & 0xFFFF)
    turned = answers | (~asks & lower_first)
    client, server = np.where(turned, target[at], source[at]), np.where(turned, source[at], target[at])
    forward = source == client[number]

    def total(values):
        return np.add.reduceat(values, at) if len(at) else values[:0]

    def largest(values):
        return np.maximum.reduceat(values, at) if len(at) else values[:0]

    gap = np.where(first, 0, np.diff(time, prepend=time[:1]))
    packets_in_total = total(np.ones(len(time), dtype=np.int64))
    sent = total(forward.astype(np.int64))
    content_sent = total(np.where(forward, content, 0))
    return Connections(
        client=client >> 16, server=server >> 16, port=server & 0xFFFF, protocol=protocol[at], start=time[at],
        duration=np.maximum(largest(time) - time[at], 0), sent=sent, received=packets_in_total - sent,
        content_sent=content_sent, content_received=total(content) - content_sent,
        largest_sent=largest(np.where(forward, content, 0)), largest_received=largest(np.where(forward, 0, content)),
        longest_gap=largest(gap),
    )


def _where_connections_start(talk, time, flags) -> np.ndarray:
    """Marks the first packet of every connection. The same two ends can connect more than once."""
    new = np.ones(len(talk), dtype=bool)
    if not len(talk):
        return new
    new[1:] = talk[1:] != talk[:-1]
    # A new request after a goodbye is a new connection.
    ended = np.cumsum((flags & (FIN | RST)) != 0)
    ended_before = ended - ((flags & (FIN | RST)) != 0)
    marks = np.flatnonzero(new | ((flags & (SYN | ACK)) == SYN))
    again = np.zeros(len(marks), dtype=bool)
    again[1:] = (talk[marks[1:]] == talk[marks[:-1]]) & (ended_before[marks[1:]] > ended_before[marks[:-1]])
    new[marks] |= again
    # So is what goes on for longer than the recorders wait.
    begin = time[np.maximum.accumulate(np.where(new, np.arange(len(new)), 0))]
    part = np.floor((time - begin) / LONGEST)
    new[1:] |= part[1:] != part[:-1]
    return new


def values_of(duration, sent, received, content_sent, content_received, largest_sent, largest_received, longest_gap) -> np.ndarray:
    """What the model looks at, for many connections at once. Times are in seconds."""
    count = sent + received
    seconds = np.maximum(duration, 1e-6)
    return np.stack([
        np.log10(1 + duration * 1e6), np.log10(1 + sent), np.log10(1 + received),
        np.log10(1 + content_sent), np.log10(1 + content_received),
        np.minimum(largest_sent, LARGEST_PACKET), np.minimum(largest_received, LARGEST_PACKET),
        np.minimum(content_sent / np.maximum(sent, 1), LARGEST_PACKET), np.minimum(content_received / np.maximum(received, 1), LARGEST_PACKET),
        np.log10(1 + duration * 1e6 / np.maximum(count - 1, 1)), np.log10(1 + longest_gap * 1e6),
        np.log10(1 + count / seconds), np.log10(1 + (content_sent + content_received) / seconds),
        received / np.maximum(count, 1),
    ], axis=1).astype(np.float32)


def values_in(connections: Connections) -> np.ndarray:
    return values_of(*(getattr(connections, name).astype(np.float64) for name in (
        'duration', 'sent', 'received', 'content_sent', 'content_received', 'largest_sent', 'largest_received', 'longest_gap')))


# ── Patterns ─────────────────────────────────────────────────────────

MANY = 20
MANY_AT_ONCE = 100
REQUESTS_AT_ONCE = 200
MOSTLY = 0.7
SHORT = 10.0
LOGIN_TIME = 60.0
LOGIN_CONTENT = 20_000
SLOW_CONTENT = 2_000
PACKETS_PER_SECOND = {UDP: 5000, ICMP: 1000, ICMP6: 1000}


def patterns_in(packets: Packets, connections: Connections, attack_like: np.ndarray) -> list[dict[str, Any]]:
    """What the connections add up to. attack_like is the model's answer for each connection."""
    c, name = connections, packets.addresses
    found: list[dict[str, Any]] = []

    def add(kind, title, chosen, **more):
        with_content = chosen[c.content_sent[chosen] + c.content_received[chosen] > 0]
        found.append({
            'kind': kind, 'title': title, 'connections': int(len(chosen)),
            # Tries that led to nothing have no content to compare. Counting them is enough.
            'attack_like': round(float(attack_like[with_content].mean()), 3) if len(with_content) > len(chosen) / 2 else None,
            'from': _names(name, c.client[chosen]), 'to': _names(name, c.server[chosen]),
            'first_seen': round(float(c.start[chosen].min()), 3), 'seconds': round(float(np.ptp(c.start[chosen] + c.duration[chosen])), 1), **more,
        })

    talks = (c.protocol == TCP) | (c.protocol == UDP)
    # A try that led to nothing: hardly anything sent and no content back.
    tries = talks & (c.content_received == 0) & (c.sent <= 3) & ((c.protocol == UDP) | (c.content_sent == 0))

    for group in _groups(MANY, talks, c.client, c.server, c.protocol):
        tried = group[tries[group]]
        ports = np.unique(c.port[tried])
        if len(ports) >= MANY and len(tried) >= MOSTLY * len(group):
            add('port_scan', f'{name[c.client[group[0]]]} tried {len(ports):,} ports of {name[c.server[group[0]]]}', group, ports=len(ports))
    scans = {(one['from'][0], one['to'][0]) for one in found}

    for group in _groups(MANY, talks, c.client, c.port, c.protocol):
        tried = group[tries[group]]
        targets = np.unique(c.server[tried])
        if len(targets) >= MANY and len(tried) >= MOSTLY * len(group):
            add('address_scan', f'{name[c.client[group[0]]]} looked for port {c.port[group[0]]} on {len(targets):,} addresses', group,
                port=int(c.port[group[0]]))

    for group in _groups(REQUESTS_AT_ONCE, c.protocol == TCP, c.server, c.port):
        tried = group[tries[group]]
        most = _most_within(c.start[tried], SHORT)
        if most >= REQUESTS_AT_ONCE and len(tried) >= MOSTLY * len(group):
            add('flood', f'{name[c.server[group[0]]]} got {most:,} empty connection requests to port {c.port[group[0]]} in {SHORT:.0f} seconds',
                tried, port=int(c.port[group[0]]))
    flooded = {(one['to'][0], one['port']) for one in found if one['kind'] == 'flood'}

    for group in _groups(MANY, c.protocol == TCP, c.client, c.server, c.port):
        client, server, port = name[c.client[group[0]]], name[c.server[group[0]]], int(c.port[group[0]])
        if (server, port) in flooded:
            continue
        guesses = group[(c.content_sent[group] > 0) & (c.content_received[group] > 0)
                        & (c.content_sent[group] < LOGIN_CONTENT) & (c.content_received[group] < LOGIN_CONTENT)]
        if port in LOGINS and len(guesses) >= MOSTLY * len(group) and _most_within(c.start[guesses], LOGIN_TIME) >= MANY:
            add('password_guessing', f'{client} signed in to {LOGINS[port]} on {server} {len(guesses):,} times', guesses, port=port)
            continue
        most = _most_within(c.start[group], SHORT)
        if most >= MANY_AT_ONCE:
            add('flood', f'{client} opened {most:,} connections to port {port} of {server} in {SHORT:.0f} seconds', group, port=port)
            continue
        slow = group[(c.content_received[group] == 0) & (c.content_sent[group] < SLOW_CONTENT) & (c.sent[group] > 2) & (c.duration[group] > SHORT)]
        held = _most_open(c.start[slow], c.start[slow] + c.duration[slow])
        if held >= MANY_AT_ONCE and len(slow) >= 0.5 * len(group):
            add('flood', f'{client} kept {held:,} unfinished requests open on port {port} of {server}', slow, port=port)

    found += _packet_floods(packets, name)
    # A scan of one computer also looks like a search for its ports elsewhere.
    return [one for one in found if one['kind'] != 'address_scan' or not any(one['from'][0] == client for client, _ in scans)]


def _packet_floods(packets: Packets, name: list[str]) -> list[dict[str, Any]]:
    found = []
    for protocol, limit in PACKETS_PER_SECOND.items():
        chosen = np.flatnonzero(packets.protocol == protocol)
        if len(chosen) < limit:
            continue
        got = np.bincount(packets.target[chosen], minlength=len(name))
        gave = np.bincount(packets.source[chosen], minlength=len(name))
        for target in np.flatnonzero((got >= limit) & (gave <= 0.01 * got)):
            into = chosen[packets.target[chosen] == target]
            most = _most_within(packets.time[into], 1.0)
            if most >= limit:
                found.append({
                    'kind': 'flood', 'title': f'{name[target]} got {most:,} {PROTOCOLS[protocol]} packets in one second without answering',
                    'connections': int(len(np.unique(packets.source[into]))), 'attack_like': None, 'packets': int(len(into)),
                    'from': _names(name, packets.source[into]), 'to': [name[target]],
                    'first_seen': round(float(packets.time[into].min()), 3), 'seconds': round(float(np.ptp(packets.time[into])), 1),
                })
    return found


def _names(name: list[str], numbers: np.ndarray, most: int = 20) -> list[str]:
    """The addresses that appear most often come first."""
    which, count = np.unique(numbers, return_counts=True)
    return [name[i] for i in which[np.argsort(-count, kind='stable')][:most]]


def _groups(least: int, wanted: np.ndarray, *keys: np.ndarray):
    """The connections that share these values, for every group with at least this many."""
    chosen = np.flatnonzero(wanted)
    if len(chosen) < least:
        return
    together = np.zeros(len(chosen), dtype=np.int64)
    for key in keys:
        _, place = np.unique(key[chosen], return_inverse=True)
        together = together * (int(place.max()) + 1) + place
        _, together = np.unique(together, return_inverse=True)
    order = np.argsort(together, kind='stable')
    for part in np.split(chosen[order], np.flatnonzero(np.diff(together[order])) + 1):
        if len(part) >= least:
            yield part


def _most_within(times: np.ndarray, seconds: float) -> int:
    """The largest number of events in any stretch of this length."""
    times = np.sort(times)
    return int((np.searchsorted(times, times + seconds, side='right') - np.arange(len(times))).max(initial=0))


def _most_open(starts: np.ndarray, ends: np.ndarray) -> int:
    """The largest number that were open at the same moment."""
    starts, ends = np.sort(starts), np.sort(ends)
    return int((np.arange(1, len(starts) + 1) - np.searchsorted(ends, starts, side='right')).max(initial=0))
