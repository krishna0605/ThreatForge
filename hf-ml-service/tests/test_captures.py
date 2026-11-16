"""Both capture formats, written by hand so that every byte is known."""
import struct

import pytest

from app.features.captures import PROTOCOLS, read_capture

QUESTION = b'\x00\x07\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00' + b'\x07example\x03com\x00' + b'\x00\x01\x00\x01'
UDP = struct.pack('!HHHH', 50000, 53, 8 + len(QUESTION), 0) + QUESTION
IPV4 = b'\x45\x00' + struct.pack('!H', 20 + len(UDP)) + b'\x00\x00\x00\x00\x40\x11\x00\x00' + bytes([10, 0, 0, 2]) + bytes([203, 0, 113, 9]) + UDP
IPV6 = b'\x60\x00\x00\x00' + struct.pack('!HBB', len(UDP), 17, 64) + bytes.fromhex('20010db8' + '00' * 11 + '01') + bytes.fromhex('20010db8' + '00' * 11 + '02') + UDP
ETHERNET = b'\x00' * 12
FROM_IPV4 = {'src_ip': '10.0.0.2', 'dst_ip': '203.0.113.9', 'protocol': 'UDP', 'src_port': 50000, 'dst_port': 53, 'dns_query': 'example.com'}


def pcap(content, link_type=1, order='<', magic=0xA1B2C3D4):
    return (struct.pack(f'{order}IHHIIII', magic, 2, 4, 0, 0, 65535, link_type)
            + struct.pack(f'{order}IIII', 1, 0, len(content), len(content)) + content)


def block(kind, body, order='<'):
    body += b'\x00' * (-len(body) % 4)
    size = struct.pack(f'{order}I', len(body) + 12)
    return struct.pack(f'{order}I', kind) + size + body + size


def pcapng(*blocks, link_type=1, order='<'):
    section = block(0x0A0D0D0A, struct.pack(f'{order}IHHq', 0x1A2B3C4D, 1, 0, -1), order)
    return section + block(1, struct.pack(f'{order}HHI', link_type, 0, 65535), order) + b''.join(blocks)


def packet(content, order='<', interface=0):
    return block(6, struct.pack(f'{order}5I', interface, 0, 0, len(content), len(content)) + content, order)


FRAME = ETHERNET + b'\x08\x00' + IPV4


def read_packets(capture):
    """What is known about each packet, in words."""
    read = read_capture(capture)
    for i in range(len(read) if read else 0):
        told = {'length': int(read.length[i])}
        if read.protocol[i] >= 0:
            told |= {'src_ip': read.addresses[read.source[i]], 'dst_ip': read.addresses[read.target[i]], 'protocol': PROTOCOLS[read.protocol[i]]}
        if read.source_port[i] >= 0:
            told |= {'src_port': int(read.source_port[i]), 'dst_port': int(read.target_port[i])}
        if i in read.questions:
            told['dns_query'] = read.questions[i]
        yield told


@pytest.mark.parametrize('capture', [
    pcap(FRAME),
    pcap(FRAME, order='>'),
    pcap(FRAME, magic=0xA1B23C4D),
    pcapng(packet(FRAME)),
    pcapng(packet(FRAME, '>'), order='>'),
    pcapng(block(3, struct.pack('<I', len(FRAME)) + FRAME)),
    pcapng(block(2, struct.pack('<HH4I', 0, 0, 0, 0, len(FRAME), len(FRAME)) + FRAME)),
], ids=['pcap', 'other byte order', 'exact times', 'pcapng', 'pcapng, other byte order', 'simple packet', 'older packet'])
def test_reads_every_format(capture):
    assert list(read_packets(capture)) == [{'length': len(FRAME), **FROM_IPV4}]


@pytest.mark.parametrize('link_type, start', [
    (1, ETHERNET + b'\x81\x00\x00\x05\x08\x00'),
    (101, b''),
    (113, b'\x00' * 14 + b'\x08\x00'),
    (276, b'\x08\x00' + b'\x00' * 18),
    (0, b'\x02\x00\x00\x00'),
], ids=['network with a number', 'VPN', 'Linux', 'newer Linux', 'own computer'])
def test_knows_other_kinds_of_connection(link_type, start):
    found, = read_packets(pcap(start + IPV4, link_type))
    assert found['dst_ip'] == '203.0.113.9' and found['dns_query'] == 'example.com'


def test_reads_long_addresses():
    found, = read_packets(pcap(ETHERNET + b'\x86\xdd' + IPV6))
    assert (found['src_ip'], found['dst_ip'], found['dst_port']) == ('2001:db8::1', '2001:db8::2', 53)


def test_later_piece_of_a_packet_has_no_ports():
    piece = IPV4[:6] + b'\x00\x10' + IPV4[8:]
    found, = read_packets(pcap(ETHERNET + b'\x08\x00' + piece))
    assert 'dst_port' not in found and found['dst_ip'] == '203.0.113.9'


def test_skips_blocks_it_does_not_know():
    assert len(list(read_packets(pcapng(block(5, b'statistics!!'), packet(FRAME), block(4, b'names...'), packet(FRAME))))) == 2


@pytest.mark.parametrize('capture', [
    b'', b'\x0a\x0d\x0d\x0a', b'not a capture at all, just text', pcapng(), pcapng(packet(FRAME, interface=9)),
    pcapng() + struct.pack('<II', 6, 4) + b'\x00' * 20, pcapng() + struct.pack('<II', 6, 0xFFFFFFF0) + b'\x00' * 20,
])
def test_broken_captures_hold_no_packets(capture):
    assert list(read_packets(capture)) == []


def test_reads_up_to_the_place_where_a_file_is_cut_off():
    for whole in (pcap(FRAME) + pcap(FRAME)[24:], pcapng(packet(FRAME), packet(FRAME))):
        assert len(list(read_packets(whole))) == 2
        assert len(list(read_packets(whole[:-20]))) == 1


def test_every_cut_is_harmless():
    for whole in (pcap(FRAME), pcapng(packet(FRAME))):
        for end in range(len(whole)):
            list(read_packets(whole[:end]))


def test_reads_times_and_content():
    for capture in (pcap(FRAME), pcapng(block(6, struct.pack('<5I', 0, 0, 1_000_000, len(FRAME), len(FRAME)) + FRAME))):
        read = read_capture(capture)
        assert read.time.tolist() == [1.0] and read.content.tolist() == [len(QUESTION)]


def test_the_service_takes_the_newer_format(authorized_client):
    answer = authorized_client.post('/analyze/network', files={'file': ('traffic.pcapng', pcapng(packet(FRAME)), 'application/octet-stream')})
    assert answer.status_code == 200
    assert answer.json()['packet_count'] == 1


@pytest.mark.parametrize('capture', [b'just text', pcapng(), pcap(FRAME)[:24]])
def test_the_service_says_when_a_capture_cannot_be_read(authorized_client, capture):
    answer = authorized_client.post('/analyze/network', files={'file': ('traffic.pcap', capture, 'application/octet-stream')})
    assert answer.status_code == 422
