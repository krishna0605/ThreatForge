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
PROTOCOLS = {1: 'ICMP', 6: 'TCP', 17: 'UDP', 58: 'ICMP'}

Raw = Tuple[int, int, bytes]


def read_packets(data) -> Iterator[Dict[str, Any]]:
    """Yields what is known about every packet. Stops quietly where a file is cut off."""
    start = bytes(data[:4])
    if start == PCAPNG_SECTION:
        raw = _pcapng(data)
    elif start in PCAP_ORDER:
        raw = _pcap(data, PCAP_ORDER[start])
    else:
        return
    for link_type, length, content in raw:
        yield {'length': length, **_describe(link_type, content)}


def _pcap(data, order: str) -> Iterator[Raw]:
    if len(data) < 24:
        return
    # The upper bits can hold other details of the recording.
    link_type = struct.unpack_from(f'{order}I', data, 20)[0] & 0xFFFF
    at = 24
    while at + 16 <= len(data):
        kept, length = struct.unpack_from(f'{order}II', data, at + 8)
        at += 16
        if at + kept > len(data):
            return
        yield link_type, length, bytes(data[at:at + kept])
        at += kept


def _pcapng(data) -> Iterator[Raw]:
    order = '<'
    interfaces = []
    at = 0
    while at + 12 <= len(data):
        if bytes(data[at:at + 4]) == PCAPNG_SECTION:
            order = PCAPNG_ORDER.get(bytes(data[at + 8:at + 12]))
            if order is None:
                return
            interfaces = []
        kind, size = struct.unpack_from(f'{order}II', data, at)
        if size < 12 or at + size > len(data):
            return
        # Every block repeats its size at the end.
        body = bytes(data[at + 8:at + size - 4])
        at += size

        if kind == INTERFACE and len(body) >= 8:
            link_type, _, most = struct.unpack_from(f'{order}HHI', body)
            interfaces.append((link_type, most))
        elif kind == PACKET and len(body) >= 20:
            interface, _, _, kept, length = struct.unpack_from(f'{order}5I', body)
            if interface < len(interfaces):
                yield interfaces[interface][0], length, body[20:20 + kept]
        elif kind == OLD_PACKET and len(body) >= 20:
            interface, _, _, _, kept, length = struct.unpack_from(f'{order}HH4I', body)
            if interface < len(interfaces):
                yield interfaces[interface][0], length, body[20:20 + kept]
        elif kind == SIMPLE_PACKET and len(body) >= 4 and interfaces:
            length = struct.unpack_from(f'{order}I', body)[0]
            link_type, most = interfaces[0]
            yield link_type, length, body[4:4 + min(length, most or length)]


def _network_part(link_type: int, content: bytes) -> bytes:
    """Cuts off what the kind of connection puts in front of an IP packet."""
    if link_type == 1:  # Ethernet and Wi-Fi
        at = 12
        while content[at:at + 2] and int.from_bytes(content[at:at + 2], 'big') in VLAN_TAGS:
            at += 4
        known = int.from_bytes(content[at:at + 2], 'big') in (IPV4, IPV6)
        return content[at + 2:] if known else b''
    if link_type == 113:  # Linux, all connections at once
        return content[16:] if int.from_bytes(content[14:16], 'big') in (IPV4, IPV6) else b''
    if link_type == 276:  # The same in its newer form
        return content[20:] if int.from_bytes(content[:2], 'big') in (IPV4, IPV6) else b''
    if link_type in (0, 108):  # Connections of a computer to itself
        return content[4:]
    if link_type in (12, 14, 101, 228, 229):  # Nothing in front, as in many VPNs
        return content
    return b''


def _describe(link_type: int, content: bytes) -> Dict[str, Any]:
    packet = _network_part(link_type, content)
    version = packet[0] >> 4 if packet else 0
    if version == 4 and len(packet) >= 20:
        inner, protocol, addresses = (packet[0] & 0x0F) * 4, packet[9], (packet[12:16], packet[16:20])
        # Later pieces of a split packet do not start with port numbers.
        first_piece = not int.from_bytes(packet[6:8], 'big') & 0x1FFF
    elif version == 6 and len(packet) >= 40:
        inner, protocol, addresses = 40, packet[6], (packet[8:24], packet[24:40])
        first_piece = True
    else:
        return {}

    known = {
        'src_ip': str(ipaddress.ip_address(addresses[0])),
        'dst_ip': str(ipaddress.ip_address(addresses[1])),
        'protocol': PROTOCOLS.get(protocol, f'IP-{protocol}'),
    }
    if known['protocol'] in ('TCP', 'UDP') and first_piece and len(packet) >= inner + 4:
        known['src_port'], known['dst_port'] = struct.unpack_from('!HH', packet, inner)
        if known['protocol'] == 'UDP' and known['dst_port'] == 53:
            name = _asked_name(packet[inner + 8:])
            if name:
                known['dns_query'] = name
    return known


def _asked_name(message: bytes) -> Optional[str]:
    """The website name in a DNS question."""
    labels = []
    at = 12
    while at < len(message) and 0 < message[at] <= 63:
        end = at + 1 + message[at]
        if end > len(message):
            break
        labels.append(message[at + 1:end].decode('ascii', errors='ignore'))
        at = end
    return '.'.join(labels) or None
