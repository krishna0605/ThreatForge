"""Builds network captures with known content: ordinary use, and imitations of attacks.

Every address belongs to a range that is reserved for private networks or for examples.
"""
import random
import struct

FIN, SYN, RST, PSH, ACK = 1, 2, 4, 8, 16
CLIENT, SERVER, OUTSIDE = '192.168.1.20', '192.168.1.5', '203.0.113.66'


def packet(source, target, source_port, target_port, flags=ACK, content=b'', protocol=6, size=None) -> bytes:
    """One IP packet. With size, the content is only counted and not stored, as recorders often do."""
    said = len(content) if size is None else size
    if protocol == 6:
        inner = struct.pack('!HHIIBBHHH', source_port, target_port, 1, 1, 5 << 4, flags, 64240, 0, 0)
    elif protocol == 17:
        inner = struct.pack('!HHHH', source_port, target_port, 8 + said, 0)
    else:
        inner = b'\x08\x00\x00\x00\x00\x01\x00\x01'
    addresses = b''.join(bytes(map(int, address.split('.'))) for address in (source, target))
    head = struct.pack('!BBHHHBBH', 0x45, 0, 20 + len(inner) + said, 1, 0, 64, protocol, 0) + addresses
    return b'\x02' * 6 + b'\x04' * 6 + b'\x08\x00' + head + inner + content


def pcap(events) -> bytes:
    """A capture file from pairs of a time and a packet."""
    parts = [struct.pack('<IHHIIII', 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1)]
    for time, data in sorted(events, key=lambda event: event[0]):
        time += 1_700_000_000
        real = 14 + int.from_bytes(data[16:18], 'big')
        parts.append(struct.pack('<IIII', int(time), int(time % 1 * 1e6), len(data), real) + data)
    return b''.join(parts)


def connection(at, source, target, source_port, port, talk=(), end=True, delay=0.02):
    """A complete TCP connection. talk lists sizes: positive ones are sent, negative ones received."""
    events = [(at, packet(source, target, source_port, port, SYN)), (at + delay, packet(target, source, port, source_port, SYN | ACK)),
              (at + delay * 1.1, packet(source, target, source_port, port, ACK))]
    at += delay * 1.2
    for size in talk:
        ends = (source, target, source_port, port) if size > 0 else (target, source, port, source_port)
        left = abs(size)
        while left > 0:
            events.append((at, packet(*ends, PSH | ACK, size=min(left, 1460))))
            left -= 1460
            at += delay / 20
        events.append((at + delay / 2, packet(ends[1], ends[0], ends[3], ends[2], ACK)))
        at += delay
    if end:
        events += [(at, packet(source, target, source_port, port, FIN | ACK)), (at + delay, packet(target, source, port, source_port, FIN | ACK)),
                   (at + delay * 1.1, packet(source, target, source_port, port, ACK))]
    return events


def question(at, name, source=CLIENT, server='192.168.1.1', port=50000):
    asked = b'\x00\x07\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00' + b''.join(bytes([len(part)]) + part.encode() for part in name.split('.')) + b'\x00\x00\x01\x00\x01'
    return [(at, packet(source, server, port, 53, content=asked, protocol=17)), (at + 0.02, packet(server, source, 53, port, size=len(asked) + 32, protocol=17))]


def browsing(seconds=300, seed=1):
    """Someone reads websites, gets mail and downloads a file."""
    chance, events, at, port = random.Random(seed), [], 0.0, 50000
    sites = [('www.example.com', '198.51.100.7'), ('mail.example.org', '198.51.100.40'), ('news.example.net', '203.0.113.20'), ('cdn.example.com', '203.0.113.99')]
    while at < seconds:
        name, address = chance.choice(sites)
        events += question(at, name, port=port)
        for _ in range(chance.randint(2, 12)):
            port += 1
            talk = [value for _ in range(chance.randint(1, 8)) for value in (chance.randint(300, 1800), -chance.randint(400, 150_000))]
            events += connection(at + chance.random(), CLIENT, address, port, 443, [600, -4200, *talk], delay=chance.uniform(0.01, 0.12))
        at += chance.expovariate(0.12)
    events += connection(40, CLIENT, '203.0.113.99', 49000, 443, [600, -4200, 500, -8_000_000], delay=0.03)
    return events


def port_scan(ports=400, open_ports=(22, 80, 443), source=OUTSIDE, target=SERVER, gap=0.01, refused=True):
    events = []
    for number in range(ports):
        at, port = number * gap, 1 + number * 7
        events.append((at, packet(source, target, 41000, port, SYN)))
        if port in open_ports:
            events += [(at + 0.02, packet(target, source, port, 41000, SYN | ACK)), (at + 0.03, packet(source, target, 41000, port, RST))]
        elif refused:
            events.append((at + 0.02, packet(target, source, port, 41000, RST | ACK)))
    return events


def address_scan(targets=60, port=445):
    return [(number * 0.05, packet(CLIENT, f'192.168.7.{number + 1}', 42000 + number, port, SYN)) for number in range(targets)]


def request_flood(requests=3000, seconds=8):
    """Connection requests from many made-up addresses that are never completed."""
    chance = random.Random(2)
    return [(seconds * number / requests, packet(f'198.51.100.{chance.randint(1, 254)}', SERVER, chance.randint(1024, 65000), 80, SYN))
            for number in range(requests)]


def web_flood(connections=900, seconds=30, sources=1):
    chance, events = random.Random(3), []
    for number in range(connections):
        source = f'203.0.113.{66 + number % sources}'
        events += connection(seconds * number / connections, source, SERVER, 20000 + number, 80, [chance.randint(300, 380), -11595], delay=0.4)
    return events


def slow_flood(connections=250):
    events = []
    for number in range(connections):
        at, port = number * 0.05, 30000 + number
        events += connection(at, OUTSIDE, SERVER, port, 80, [230], end=False)
        events += [(at + wait, packet(OUTSIDE, SERVER, port, 80, PSH | ACK, size=8)) for wait in (15, 30, 45, 60)]
    return events


def packet_flood(protocol=17, count=20000, seconds=2):
    return [(seconds * number / count, packet(OUTSIDE, SERVER, 5353, 9000, size=512, protocol=protocol)) for number in range(count)]


def password_guessing(port=22, tries=80, gap=0.8):
    talk = {21: [16, -34, 14, -22], 22: [40, -40, 1000, -1000, 30, -280, 16, 44, -44, 60, -52, 148, -52]}.get(port, [120, -140, 600, -300, 500, -80])
    return [event for number in range(tries) for event in connection(number * gap, OUTSIDE, SERVER, 45000 + number, port, talk)]


ATTACKS = {
    'port_scan': [port_scan(), port_scan(60, gap=2), port_scan(refused=False)],
    'address_scan': [address_scan()],
    'flood': [request_flood(), web_flood(), web_flood(2400, 30, 3), slow_flood(), packet_flood(), packet_flood(1)],
    'password_guessing': [password_guessing(), password_guessing(21, 60, 0.5), password_guessing(3389, 40, 1.0)],
}
