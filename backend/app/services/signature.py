"""Who signed a Windows program, and whether that signature can be trusted.

`osslsigncode` compares the signed checksum with the file and follows the certificates up to an
authority. Which authorities count is Microsoft's own list, so publishers from every country are
treated alike. The program is never run.
"""
import logging
import os
import re
import shutil
import tempfile
import warnings
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any

from cryptography import x509
from cryptography.hazmat.primitives.serialization import pkcs7
from cryptography.x509.oid import NameOID

from . import public_lists
from .off_the_loop import output_of
from .public_lists import ListUnavailable

logger = logging.getLogger('threatforge.signature')

GENUINE = 'genuine'      # signed by the publisher and not changed since
CHANGED = 'changed'      # signed once, but the file is not the same any more
WITHDRAWN = 'withdrawn'  # the authority had taken the certificate back when it was used
UNKNOWN = 'unknown'      # signed, but no known authority stands behind it
NONE = 'none'            # not signed

TOOL, TOOL_SECONDS = 'osslsigncode', 40
TOO_LATE = (124, 137, -9)  # how `timeout` ends when it had to stop the tool
LARGEST_LIST, KEEP_LIST_SECONDS = 20_000_000, 24 * 3600
PADDING = 16  # a signature is filled up with a few zeros
SERIAL = re.compile(r"Signer's certificate:.*?Serial\s*:\s*([0-9A-F]+)", re.DOTALL)
STAMP = re.compile(r'Timestamp time:\s*(\w{3}\s+\d+ \d\d:\d\d:\d\d \d{4}) GMT')


class ToolMissing(Exception):
    """This server cannot check signatures."""


def check(path: str, data: bytes, online: bool = True) -> dict[str, Any]:
    """What the signature of a program says. `state` is one of the words above."""
    block = _signature_block(data)
    if not block:
        return {'state': NONE}
    tool, clock = shutil.which(TOOL), shutil.which('timeout')
    if not tool or not clock:
        raise ToolMissing()
    ended, said = output_of([
        clock, '--signal=KILL', str(TOOL_SECONDS),
        tool, 'verify', '-ignore-crl', '-CAfile', _authorities()[0], '-TSA-CAfile', _authorities()[0], '-in', path])
    if ended in TOO_LATE:
        raise TimeoutError(f'{TOOL} took too long')
    said = said.decode('utf-8', errors='replace')

    signer, chain = _signer(block, said)
    answer = {'state': UNKNOWN, **_about(signer), 'signed_at': _iso(_stamp(said))}
    if 'MISMATCH' in said:
        return {**answer, 'state': CHANGED}
    if ended != 0 or signer is None or not _still_trusted(chain, _stamp(said)):
        return answer
    answer['state'] = GENUINE
    # Anyone can put data next to a signature without breaking it. Some installers do that too.
    extra = len(block[_der_length(block):].rstrip(b'\0'))
    if extra > PADDING:
        answer['not_covered'] = extra
    if online:
        answer.update(_withdrawn(signer, chain, _stamp(said)))
    return answer


def _signature_block(data: bytes) -> bytes:
    """The signature inside a program, or nothing."""
    try:
        head = int.from_bytes(data[60:64], 'little')
        if data[head:head + 4] != b'PE\0\0':
            return b''
        entry = head + 24 + {0x10B: 96, 0x20B: 112}[int.from_bytes(data[head + 24:head + 26], 'little')] + 4 * 8
        start, size = (int.from_bytes(data[at:at + 4], 'little') for at in (entry, entry + 4))
        return data[start + 8:start + size] if start and size > 8 and start < len(data) else b''
    except KeyError:
        return b''


def _der_length(block: bytes) -> int:
    if len(block) < 2 or block[1] < 0x80:
        return 2 + (block[1] if len(block) > 1 else 0)
    size = block[1] & 0x7F
    return 2 + size + int.from_bytes(block[2:2 + size], 'big')


def _signer(block: bytes, said: str):
    """The certificate of the publisher, followed by those that stand behind it."""
    serial = SERIAL.search(said)
    try:
        inside = pkcs7.load_der_pkcs7_certificates(block[:_der_length(block)])
    except (ValueError, TypeError):
        return None, []
    # The tool stops early on a changed file. Then it is the certificate that made no other one.
    makers = {one.issuer for one in inside if one.issuer != one.subject}
    signer = next((one for one in inside if serial and one.serial_number == int(serial[1], 16)), None) \
        or next((one for one in inside if not serial and one.subject not in makers), None)
    if signer is None:
        return None, []
    chain = [signer]
    while len(chain) < 8 and chain[-1].issuer != chain[-1].subject:
        above = next((one for one in inside if one.subject == chain[-1].issuer and one not in chain), None)
        if above is None:
            break
        chain.append(above)
    return signer, chain


def _name(name: x509.Name, *kinds) -> str | None:
    return next((str(found[0].value) for found in map(name.get_attributes_for_oid, kinds) if found), None)


def _about(signer: x509.Certificate | None) -> dict[str, Any]:
    if signer is None:
        return {'signer': None}
    return {
        'signer': _name(signer.subject, NameOID.ORGANIZATION_NAME, NameOID.COMMON_NAME),
        'country': _name(signer.subject, NameOID.COUNTRY_NAME),
        'authority': _name(signer.issuer, NameOID.COMMON_NAME, NameOID.ORGANIZATION_NAME),
        'serial': f'{signer.serial_number:x}',
        'valid_from': _iso(signer.not_valid_before_utc),
        'valid_until': _iso(signer.not_valid_after_utc),
    }


def _stamp(said: str) -> datetime | None:
    """When it was signed, confirmed by a second authority. Without that, nobody knows."""
    found = STAMP.search(said)
    if not found:
        return None
    return datetime.strptime(' '.join(found[1].split()), '%b %d %H:%M:%S %Y').replace(tzinfo=timezone.utc)


def _iso(at: datetime | None) -> str | None:
    return at.isoformat() if at else None


# ── Authorities ──────────────────────────────────────────────────────

@lru_cache(maxsize=1)
def _authorities() -> tuple[str, dict[x509.Name, list[dict]]]:
    """A file with the authorities that may vouch for programs, and until when each of them may."""
    import mscerts

    with open(mscerts.where(stl=False), encoding='utf-8') as source:
        text = source.read()
    kept, limits = [], {}
    entry = r'((?:#[^\n]*\n)*)(-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----)'
    for about, pem in re.findall(entry, text, re.DOTALL):
        notes = dict(re.findall(r'# ([^:]+): (.*)', about))
        uses = notes.get('Extended key usages')
        if uses and 'code_signing' not in uses and 'time_stamping' not in uses:
            continue
        kept.append(pem)
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')  # a few old authorities do not follow every rule
            subject = x509.load_pem_x509_certificate(pem.encode()).subject
        limits.setdefault(subject, []).append({
            'signs_programs': not uses or 'code_signing' in uses,
            'signed_until': _limit(notes, 'Disallowed Filetime', 'Disallowed extended key usages'),
            'issued_until': _limit(notes, 'Not before Filetime', 'Not before extended key usages'),
        })
    file, path = tempfile.mkstemp(prefix='authorities-', suffix='.pem')
    with os.fdopen(file, 'w', encoding='ascii') as target:
        target.write('\n'.join(kept))
    return path, limits


def _limit(notes: dict[str, str], date: str, uses: str) -> datetime | None:
    if date not in notes or 'code_signing' not in notes.get(uses, 'code_signing'):
        return None
    return datetime.fromisoformat(notes[date])


def _still_trusted(chain: list[x509.Certificate], signed: datetime | None) -> bool:
    """Whether Microsoft trusted the authority at the time of the signature."""
    limits = _authorities()[1]
    at = signed or datetime.now(timezone.utc)
    for certificate in chain:
        for name in (certificate.issuer, certificate.subject):
            for limit in limits.get(name, ()):
                if limit['signs_programs'] \
                        and not (limit['signed_until'] and at >= limit['signed_until']) \
                        and not (limit['issued_until'] and chain[0].not_valid_before_utc >= limit['issued_until']):
                    return True
    return False


# ── Withdrawn certificates ───────────────────────────────────────────

def _withdrawn(signer: x509.Certificate, chain: list[x509.Certificate], signed: datetime | None) -> dict[str, Any]:
    """Look the certificate up in the list that its authority publishes.

    A thief can sign with a stolen certificate until the authority withdraws it. The authority then
    names a date, and signatures from before that date still count.
    """
    if len(chain) < 2:
        return {}
    try:
        points = signer.extensions.get_extension_for_class(x509.CRLDistributionPoints).value
    except (x509.ExtensionNotFound, ValueError):
        return {}
    addresses = [str(name.value) for point in points for name in point.full_name or ()
                 if isinstance(name, x509.UniformResourceIdentifier) and str(name.value).startswith('http')]
    for address in addresses[:2]:
        try:
            listed = public_lists.remembered(
                f'withdrawn {address}', KEEP_LIST_SECONDS, lambda: _read_list(address, chain[1]))
        except ListUnavailable as problem:
            logger.info('The list of withdrawn certificates at %s could not be read: %s', address, problem)
            continue
        entry = listed.get_revoked_certificate_by_serial_number(signer.serial_number)
        if entry is None:
            return {'withdrawn_checked': True}
        at = entry.revocation_date_utc
        return {
            'withdrawn_checked': True, 'withdrawn_at': _iso(at),
            **({'state': WITHDRAWN} if signed is None or at <= signed else {}),
        }
    return {'withdrawn_checked': False}


def _read_list(address: str, authority: x509.Certificate) -> x509.CertificateRevocationList:
    data = public_lists.fetch(address, LARGEST_LIST)
    try:
        load = x509.load_pem_x509_crl if (data or b'').startswith(b'-----') else x509.load_der_x509_crl
        listed = load(data or b'')
        genuine = listed.issuer == authority.subject and listed.is_signature_valid(authority.public_key())
    except (ValueError, TypeError) as error:
        raise ListUnavailable('not a list of certificates') from error
    if not genuine:
        raise ListUnavailable('not signed by the authority')
    return listed
