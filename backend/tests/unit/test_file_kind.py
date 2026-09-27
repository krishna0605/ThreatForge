"""Files are recognized by their contents, not by their names."""
import pytest

from app.services.file_kind import detect_kind


@pytest.mark.parametrize("data,filename,kind,extension", [
    (b'MZ\x90\x00', 'invoice.pdf', 'program', '.exe'),
    (b'\x7fELF\x02', 'tool.bin', 'program', '.bin'),
    (b'\x89PNG\r\n\x1a\n', 'photo.jpg', 'image', '.png'),
    (b'RIFF\x00\x00\x00\x00WEBP', 'photo.webp', 'image', '.webp'),
    (b'RIFF\x00\x00\x00\x00WAVE', 'sound.wav', 'media', '.wav'),
    (b'BM\x00\x00', 'picture.bmp', 'image', '.bmp'),
    (b'BM is how this note starts', 'note.txt', 'text', '.txt'),
    (b'\xd4\xc3\xb2\xa1', 'traffic.bin', 'capture', '.pcap'),
    (b'\x0a\x0d\x0d\x0a', 'traffic.pcap', 'capture', '.pcapng'),
    (b'PK\x03\x04', 'report.docx', 'document', '.docx'),
    (b'PK\x03\x04', 'files.zip', 'archive', '.zip'),
    (b'%PDF-1.7', 'report.pdf', 'document', '.pdf'),
    (b'print("hello")', 'script.py', 'text', '.py'),
    (b'\x00\x01\x02', 'data.bin', 'other', '.bin'),
    (b'', '', 'other', ''),
])
def test_kind_of_a_file(data, filename, kind, extension):
    found = detect_kind(data, filename)
    assert (found['kind'], found['extension']) == (kind, extension)
    assert found['label']
