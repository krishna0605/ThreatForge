"""Signatures of Windows programs. The outside tool is replaced here, the system test uses the real one."""
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import pkcs7
from cryptography.x509.oid import NameOID

from app.services import public_lists, signature
from tests.windows_program import program

SIGNED = Path(__file__).parents[3] / 'tests/system/signed'
DAY = timedelta(days=1)
NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)
LIST = 'http://lists.example/withdrawn.crl'


def certificate(name, key, issuer=None, issuer_key=None, address=None):
    who = x509.Name([x509.NameAttribute(NameOID.COUNTRY_NAME, 'IN'), x509.NameAttribute(NameOID.ORGANIZATION_NAME, name)])
    made = x509.CertificateBuilder().subject_name(who).issuer_name(issuer or who).public_key(key.public_key()) \
        .serial_number(x509.random_serial_number()).not_valid_before(NOW - 300 * DAY).not_valid_after(NOW + 300 * DAY)
    if address:
        made = made.add_extension(x509.CRLDistributionPoints([x509.DistributionPoint(
            [x509.UniformResourceIdentifier(address)], None, None, None)]), critical=False)
    return made.sign(issuer_key or key, hashes.SHA256())


ROOT_KEY, SIGNER_KEY = ec.generate_private_key(ec.SECP256R1()), ec.generate_private_key(ec.SECP256R1())
ROOT = certificate('Good Authority', ROOT_KEY)
SIGNER = certificate('Example Ltd', SIGNER_KEY, ROOT.subject, ROOT_KEY, LIST)


def signed(extra=b'') -> bytes:
    """A program with the certificates of a signature."""
    data = bytearray(program())
    block = pkcs7.serialize_certificates([ROOT, SIGNER], serialization.Encoding.DER) + extra
    entry = 64 + 24 + 112 + 4 * 8
    data[entry:entry + 8] = len(data).to_bytes(4, 'little') + (len(block) + 8).to_bytes(4, 'little')
    return bytes(data) + (len(block) + 8).to_bytes(4, 'little') + b'\0\2\2\0' + block


def withdrawn_list(serial=None, on=NOW, key=ROOT_KEY) -> bytes:
    made = x509.CertificateRevocationListBuilder().issuer_name(ROOT.subject).last_update(NOW).next_update(NOW + 7 * DAY)
    if serial:
        made = made.add_revoked_certificate(
            x509.RevokedCertificateBuilder().serial_number(serial).revocation_date(on).build())
    return made.sign(key, hashes.SHA256()).public_bytes(serialization.Encoding.DER)


@pytest.fixture
def ask(monkeypatch):
    """Check a program with a made-up answer of the tool and of the authority."""
    def run(data=None, ok=True, mismatch=False, at='Jun  1 00:00:00 2026', listed=None, limits=None, online=True,
            late=False):
        said = f"Signer's certificate:\n Signer #0:\n Serial : {SIGNER.serial_number:X}\n"
        said += f'Timestamp time: {at} GMT\n' if at else ''
        said += 'Calculated message digest : 00  MISMATCH!!!\n' if mismatch else ''
        monkeypatch.setattr(signature.shutil, 'which', lambda name: f'/usr/bin/{name}')
        ended = 0 if ok and not mismatch else 1
        monkeypatch.setattr(signature, 'output_of', lambda command: (137 if late else ended, said.encode()))
        rule = {'signs_programs': True, 'signed_until': None, 'issued_until': None, **(limits or {})}
        monkeypatch.setattr(signature, '_authorities', lambda: ('authorities.pem', {ROOT.subject: [rule]}))

        def fetch(address, limit):
            assert address == LIST
            if isinstance(listed, Exception):
                raise listed
            return listed or withdrawn_list()
        monkeypatch.setattr(public_lists, 'fetch', fetch)
        public_lists.forget_all()
        return signature.check('a.exe', data or signed(), online)
    return run


def test_a_program_without_a_signature_needs_no_tool(monkeypatch):
    monkeypatch.setattr(signature, 'output_of', None)
    for data in (program(), b'MZ', b'MZ' + bytes(100), b''):
        assert signature.check('a.exe', data) == {'state': 'none'}


def test_a_genuine_signature_names_its_maker(ask):
    answer = ask()
    assert {key: answer[key] for key in ('state', 'signer', 'country', 'authority', 'withdrawn_checked')} == {
        'state': 'genuine', 'signer': 'Example Ltd', 'country': 'IN', 'authority': 'Good Authority', 'withdrawn_checked': True}
    assert answer['signed_at'] == '2026-06-01T00:00:00+00:00' and 'not_covered' not in answer


def test_changed_and_unconfirmed_signatures(ask):
    assert ask(mismatch=True)['state'] == 'changed'
    assert (ask(ok=False)['state'], ask(ok=False)['signer']) == ('unknown', 'Example Ltd')


@pytest.mark.parametrize('limits,state', [
    ({'signed_until': NOW - DAY}, 'unknown'), ({'signed_until': NOW + DAY}, 'genuine'),
    ({'issued_until': NOW - 400 * DAY}, 'unknown'), ({'issued_until': NOW}, 'genuine'), ({'signs_programs': False}, 'unknown'),
])
def test_authorities_that_microsoft_no_longer_trusts(ask, limits, state):
    assert ask(limits=limits)['state'] == state


@pytest.mark.parametrize('on,at,state', [
    (NOW - DAY, 'Jun  1 00:00:00 2026', 'withdrawn'), (NOW, 'Jun  1 00:00:00 2026', 'withdrawn'),
    (NOW + DAY, 'Jun  1 00:00:00 2026', 'genuine'), (NOW + DAY, None, 'withdrawn'),
])
def test_withdrawn_certificates(ask, on, at, state):
    """Signatures from before the certificate was withdrawn still count, if the time is confirmed."""
    answer = ask(listed=withdrawn_list(SIGNER.serial_number, on), at=at)
    assert (answer['state'], answer['withdrawn_at']) == (state, on.isoformat())


@pytest.mark.parametrize('listed', [
    public_lists.ListUnavailable('silent'), b'something else', withdrawn_list(SIGNER.serial_number, key=SIGNER_KEY),
])
def test_a_list_that_cannot_be_used_changes_nothing(ask, listed):
    answer = ask(listed=listed)
    assert (answer['state'], answer['withdrawn_checked']) == ('genuine', False)


def test_nobody_is_asked_when_the_lookup_is_off(ask):
    assert 'withdrawn_checked' not in ask(online=False, listed=AssertionError('asked'))


def test_data_hidden_next_to_a_signature(ask):
    assert ask(signed(b'\0' * 7))['state'] == 'genuine'
    assert ask(signed(b'something else entirely'))['not_covered'] == 23


def test_a_tool_that_does_not_finish(ask):
    with pytest.raises(TimeoutError):
        ask(late=True)


def test_a_server_without_the_tool(monkeypatch):
    monkeypatch.setattr(signature.shutil, 'which', lambda name: None)
    with pytest.raises(signature.ToolMissing):
        signature.check('a.exe', signed())


def test_the_list_of_authorities():
    path, limits = signature._authorities()
    assert Path(path).read_text().count('BEGIN CERTIFICATE') > 200
    assert any('DigiCert' in name.rfc4514_string() for name in limits)
    assert any(limit['signed_until'] for entry in limits.values() for limit in entry)


@pytest.mark.skipif(not signature.shutil.which(signature.TOOL), reason='the tool is not installed here')
def test_real_files(tmp_path):
    data = (SIGNED / 'genuine.dll').read_bytes()
    changed = data[:3000] + bytes([data[3000] ^ 1]) + data[3001:]
    for contents, state, signer in (
            (data, 'genuine', 'Microsoft Corporation'), (changed, 'changed', 'Microsoft Corporation'),
            ((SIGNED / 'self_made.exe').read_bytes(), 'unknown', 'Example Ltd')):
        path = tmp_path / 'a.exe'
        path.write_bytes(contents)
        answer = signature.check(str(path), contents, online=False)
        assert (answer['state'], answer['signer']) == (state, signer)
