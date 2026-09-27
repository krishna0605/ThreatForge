"""Works out what a file really is from its first bytes, with its name as a fallback."""
import os

PROGRAM, IMAGE, CAPTURE, DOCUMENT = 'program', 'image', 'capture', 'document'
ARCHIVE, MEDIA, TEXT, OTHER = 'archive', 'media', 'text', 'other'

LABELS = {
    PROGRAM: 'Program', IMAGE: 'Image', CAPTURE: 'Network capture', DOCUMENT: 'Document',
    ARCHIVE: 'Archive', MEDIA: 'Audio or video', TEXT: 'Text or script', OTHER: 'Other file',
}

# These are compressed or carry encrypted traffic, so their contents normally look random.
LOOKS_RANDOM = {IMAGE, DOCUMENT, ARCHIVE, MEDIA, CAPTURE}

_SIGNATURES = (
    (b'MZ', PROGRAM, '.exe'),
    (b'\x7fELF', PROGRAM, '.bin'),
    (b'\x89PNG\r\n\x1a\n', IMAGE, '.png'),
    (b'\xff\xd8\xff', IMAGE, '.jpg'),
    (b'GIF87a', IMAGE, '.gif'),
    (b'GIF89a', IMAGE, '.gif'),
    (b'BM', IMAGE, '.bmp'),
    (b'\xd4\xc3\xb2\xa1', CAPTURE, '.pcap'),
    (b'\xa1\xb2\xc3\xd4', CAPTURE, '.pcap'),
    (b'\x4d\x3c\xb2\xa1', CAPTURE, '.pcap'),
    (b'\xa1\xb2\x3c\x4d', CAPTURE, '.pcap'),
    (b'\x0a\x0d\x0d\x0a', CAPTURE, '.pcapng'),
    (b'%PDF', DOCUMENT, '.pdf'),
    (b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1', DOCUMENT, '.doc'),
    (b'PK\x03\x04', ARCHIVE, '.zip'),
    (b'Rar!', ARCHIVE, '.rar'),
    (b'7z\xbc\xaf\x27\x1c', ARCHIVE, '.7z'),
    (b'ID3', MEDIA, '.mp3'),
    (b'RIFF', MEDIA, '.wav'),
)

_BY_EXTENSION = {
    DOCUMENT: {'.docx', '.xlsx', '.doc', '.xls', '.pdf'},
    TEXT: {'.txt', '.csv', '.json', '.xml', '.js', '.py', '.ps1', '.bat', '.sh'},
    MEDIA: {'.mp3', '.wav'},
}


def detect_kind(data: bytes, filename: str = '') -> dict:
    """Return the kind, a readable label and the extension that matches the contents."""
    extension = os.path.splitext(filename)[1].lower()
    for signature, kind, real_extension in _SIGNATURES:
        if not data.startswith(signature):
            continue
        # Office documents are zip files, and two letters are a weak sign of a bitmap.
        if kind == ARCHIVE and extension in ('.docx', '.xlsx'):
            return _kind(DOCUMENT, extension)
        if signature == b'BM' and extension != '.bmp':
            continue
        if signature == b'RIFF' and data[8:12] == b'WEBP':
            return _kind(IMAGE, '.webp')
        return _kind(kind, real_extension)
    for kind, extensions in _BY_EXTENSION.items():
        if extension in extensions:
            return _kind(kind, extension)
    return _kind(OTHER, extension)


def _kind(kind: str, extension: str) -> dict:
    return {'kind': kind, 'label': LABELS[kind], 'extension': extension}
