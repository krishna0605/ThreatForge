"""Reads the packets of a network capture, in the older pcap and the newer pcapng format.

Finding where each packet starts goes one by one. Everything after that is done for many packets at
the same time, so that a capture of 50 MB takes about a second.
"""
import ipaddress
import struct
from dataclasses import dataclass, field

import numpy as np

PCAPNG_SECTION = b'\x0a\x0d\x0d\x0a'
# The first four bytes say in which order numbers are written, and how exact the times are.
PCAP_ORDER = {
    b'\xd4\xc3\xb2\xa1': ('<', 1e-6), b'\xa1\xb2\xc3\xd4': ('>', 1e-6),
    b'\x4d\x3c\xb2\xa1': ('<', 1e-9), b'\xa1\xb2\x3c\x4d': ('>', 1e-9),
}
PCAPNG_ORDER = {b'\x4d\x3c\x2b\x1a': '<', b'\x1a\x2b\x3c\x4d': '>'}

INTERFACE, OLD_PACKET, SIMPLE_PACKET, PACKET = 1, 2, 3, 6
IPV4, IPV6, VLAN_TAGS = 0x0800, 0x86DD, (0x8100, 0x88A8)
ICMP, TCP, UDP, ICMP6 = 1, 6, 17, 58
PROTOCOLS = {ICMP: 'ICMP', TCP: 'TCP', UDP: 'UDP', ICMP6: 'ICMP'}
FIN, SYN, RST, ACK = 1, 2, 4, 16

# Enough for every header in front of the content.
HEAD = 128
TOGETHER = 65536
MOST_QUESTIONS = 50_000
UNKNOWN = -1


@dataclass
class Packets:
    """One entry per packet. Where something is not known, it says -1."""
    time: np.ndarray
    length: np.ndarray
    protocol: np.ndarray
    source: np.ndarray
    target: np.ndarray
    source_port: np.ndarray
    target_port: np.ndarray
    flags: np.ndarray
    content: np.ndarray
    addresses: list[str] = field(default_factory=list)
    questions: dict[int, str] = field(default_factory=dict)

    def __len__(self) -> int:
        return len(self.length)


def read_capture(data: bytes) -> Packets | None:
    """Everything up to the place where a file is cut off. None when it holds no packets."""
    start = bytes(data[:4])
    if start == PCAPNG_SECTION:
        found = _pcapng(data)
    elif start in PCAP_ORDER:
        found = _pcap(data, *PCAP_ORDER[start])
    else:
        return None
    if not found:
        return None
    columns = list(zip(*found))
    at, kept, length, link = (np.array(column, dtype=np.int64) for column in columns[:4])
    time = np.array(columns[4], dtype=np.float64)
    raw = np.frombuffer(data, dtype=np.uint8)
    parts = [_describe(raw, at[i:i + TOGETHER], kept[i:i + TOGETHER], length[i:i + TOGETHER], link[i:i + TOGETHER])
             for i in range(0, len(at), TOGETHER)]
    whole = {name: np.concatenate([part[name] for part in parts]) for name in parts[0]}
    source, target, addresses = _numbered(whole.pop('source'), whole.pop('target'), whole['protocol'] >= 0)
    content_at = whole.pop('content_at')
    packets = Packets(time, length, source=source, target=target, addresses=addresses, **whole)

    asked = np.flatnonzero((packets.protocol == UDP) & (packets.target_port == 53))[:MOST_QUESTIONS]
    for i in asked.tolist():
        name = _asked_name(data[at[i] + content_at[i]:at[i] + kept[i]])
        if name:
            packets.questions[i] = name
    return packets


# ── Where each packet starts ─────────────────────────────────────────

def _pcap(data: bytes, order: str, unit: float) -> list[tuple]:
    if len(data) < 24:
        return []
    # The upper bits can hold other details of the recording.
    link = struct.unpack_from(f'{order}I', data, 20)[0] & 0xFFFF
    read, end, at, found = struct.Struct(f'{order}4I').unpack_from, len(data), 24, []
    while at + 16 <= end:
        seconds, fraction, kept, length = read(data, at)
        at += 16
        if at + kept > end:
            break
        found.append((at, kept, length, link, seconds + fraction * unit))
        at += kept
    return found


def _pcapng(data: bytes) -> list[tuple]:
    order, interfaces, at, end, found = '<', [], 0, len(data), []
    while at + 12 <= end:
        if data[at:at + 4] == PCAPNG_SECTION:
            order = PCAPNG_ORDER.get(bytes(data[at + 8:at + 12]))
            if order is None:
                break
            interfaces = []
        kind, size = struct.unpack_from(f'{order}II', data, at)
        if size < 12 or at + size > end:
            break
        # Every block repeats its size at the end.
        body, room = at + 8, size - 12
        at += size

        if kind == INTERFACE and room >= 8:
            link, _, most = struct.unpack_from(f'{order}HHI', data, body)
            interfaces.append((link, most, _clock(data[body + 8:body + room], order)))
        elif kind in (PACKET, OLD_PACKET) and room >= 20:
            shape = f'{order}5I' if kind == PACKET else f'{order}HxxIIII'
            interface, high, low, kept, length = struct.unpack_from(shape, data, body)
            if interface < len(interfaces):
                link, _, unit = interfaces[interface]
                found.append((body + 20, min(kept, room - 20), length, link, ((high << 32) + low) * unit))
        elif kind == SIMPLE_PACKET and room >= 4 and interfaces:
            length = struct.unpack_from(f'{order}I', data, body)[0]
            link, most, _ = interfaces[0]
            found.append((body + 4, min(length, most or length, room - 4), length, link, 0.0))
    return found


def _clock(options: bytes, order: str) -> float:
    """How long one step of the clock of this connection takes. Usually a millionth of a second."""
    at = 0
    while at + 4 <= len(options):
        kind, size = struct.unpack_from(f'{order}HH', options, at)
        if kind == 9 and size == 1 and at + 4 < len(options):
            step = options[at + 4]
            return 2.0 ** -(step & 0x7F) if step & 0x80 else 10.0 ** -step
        if kind == 0:
            break
        at += 4 + size + -size % 4
    return 1e-6


# ── What each packet says ────────────────────────────────────────────

def _describe(raw, at, kept, length, link) -> dict[str, np.ndarray]:
    count = len(at)
    row = np.arange(count)
    places = at[:, None] + np.arange(HEAD)
    inside = np.arange(HEAD) < kept[:, None]
    head = np.where(inside, raw[np.where(inside, places, 0)], 0).astype(np.int64)

    def byte(place):
        return head[row, np.clip(place, 0, HEAD - 1)]

    def pair(place):
        return byte(place) << 8 | byte(place + 1)

    start = _network_part(link, pair, count)
    version = np.where(start >= 0, byte(start) >> 4, 0)
    four = (version == 4) & (kept - start >= 20)
    six = (version == 6) & (kept - start >= 40)
    known = four | six

    inner = np.where(four, (byte(start) & 0x0F) * 4, 40)
    protocol = np.where(known, byte(start + np.where(four, 9, 6)), UNKNOWN)
    whole = np.where(four, pair(start + 2), 40 + pair(start + 4))
    # Some computers record packets before the length is filled in.
    whole = np.where(whole <= inner, length - start, whole)
    # Later pieces of a split packet do not start with port numbers.
    first_piece = ~four | (pair(start + 6) & 0x1FFF == 0)
    second = start + inner
    talks = known & ((protocol == TCP) | (protocol == UDP)) & first_piece & (kept >= second + 4)
    tcp = talks & (protocol == TCP) & (kept >= second + 14)
    own = np.where(tcp, (byte(second + 12) >> 4) * 4, np.where(talks, 8, 0))

    # Both kinds of address in 16 bytes. The short ones are written as ::ffff:a.b.c.d.
    def address(short, long):
        columns = np.arange(16)
        late = head[row[:, None], np.clip((start + short)[:, None] + columns - 12, 0, HEAD - 1)]
        full = head[row[:, None], np.clip((start + long)[:, None] + columns, 0, HEAD - 1)]
        lead = np.where((columns == 10) | (columns == 11), 0xFF, 0)
        return np.where(four[:, None], np.where(columns >= 12, late, lead), full).astype(np.uint8)

    return {
        'protocol': protocol.astype(np.int16),
        'source': address(12, 8), 'target': address(16, 24),
        'source_port': np.where(talks, pair(second), UNKNOWN).astype(np.int32),
        'target_port': np.where(talks, pair(second + 2), UNKNOWN).astype(np.int32),
        'flags': np.where(tcp, byte(second + 13), 0).astype(np.uint8),
        'content': np.where(known, np.maximum(whole - inner - own, 0), 0),
        'content_at': np.where(talks, second + own, 0),
    }


def _network_part(link, pair, count: int) -> np.ndarray:
    """Where the IP packet starts, after what the kind of connection puts in front of it."""
    start = np.full(count, UNKNOWN, dtype=np.int64)

    def is_ip(kind):
        return (kind == IPV4) | (kind == IPV6)

    ethernet = link == 1  # Ethernet and Wi-Fi
    if ethernet.any():
        place = np.full(count, 12, dtype=np.int64)
        for _ in range(4):
            place = np.where(np.isin(pair(place), VLAN_TAGS), place + 4, place)
        start = np.where(ethernet & is_ip(pair(place)), place + 2, start)
    zero = np.zeros(count, dtype=np.int64)
    start = np.where((link == 113) & is_ip(pair(zero + 14)), 16, start)  # Linux, all connections at once
    start = np.where((link == 276) & is_ip(pair(zero)), 20, start)  # The same in its newer form
    start = np.where((link == 0) | (link == 108), 4, start)  # Connections of a computer to itself
    return np.where(np.isin(link, (12, 14, 101, 228, 229)), 0, start)  # Nothing in front, as in many VPNs


def _numbered(source: np.ndarray, target: np.ndarray, known: np.ndarray) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Gives every address a number, and lists the addresses in that order."""
    halves = np.concatenate([source[known], target[known]]).copy().view('>u8')
    if not len(halves):
        nothing = np.full(len(known), UNKNOWN, dtype=np.int32)
        return nothing, nothing, []
    high, high_place = np.unique(halves[:, 0], return_inverse=True)
    low, low_place = np.unique(halves[:, 1], return_inverse=True)
    both, place = np.unique(high_place.ravel() * len(low) + low_place.ravel(), return_inverse=True)
    names = []
    for one in both.tolist():
        written = int(high[one // len(low)]) << 64 | int(low[one % len(low)])
        short = written >> 32 == 0xFFFF
        names.append(str(ipaddress.IPv4Address(written & 0xFFFFFFFF) if short else ipaddress.IPv6Address(written)))
    numbers = np.full((2, len(known)), UNKNOWN, dtype=np.int32)
    numbers[:, known] = place.reshape(2, -1)
    return numbers[0], numbers[1], names


def _asked_name(message: bytes) -> str | None:
    """The website name in a DNS question."""
    labels, at = [], 12
    while at < len(message) and 0 < message[at] <= 63:
        end = at + 1 + message[at]
        if end > len(message):
            break
        labels.append(message[at + 1:end].decode('ascii', errors='ignore'))
        at = end
    return '.'.join(labels) or None
