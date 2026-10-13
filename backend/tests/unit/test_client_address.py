"""The visitor's address behind the proxies of the hosting providers."""
import pytest

from app.middleware.client_address import ClientAddress, address_header


@pytest.fixture(autouse=True)
def no_provider(monkeypatch):
    for name in ('CLIENT_ADDRESS_HEADER', 'RENDER', 'RAILWAY_ENVIRONMENT_ID'):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize('setting, header', [
    ({}, ''),
    ({'RENDER': 'true'}, 'CF-Connecting-IP'),
    ({'RAILWAY_ENVIRONMENT_ID': 'abc'}, 'X-Real-IP'),
    ({'RENDER': 'true', 'CLIENT_ADDRESS_HEADER': ''}, ''),
    ({'CLIENT_ADDRESS_HEADER': 'X-Visitor'}, 'X-Visitor'),
])
def test_each_provider_has_its_own_header(monkeypatch, setting, header):
    for name, value in setting.items():
        monkeypatch.setenv(name, value)
    assert address_header() == header


@pytest.mark.parametrize('given, seen', [
    ('203.0.113.5', '203.0.113.5'), ('2001:db8::1', '2001:db8::1'), ('made up', '10.0.0.1'), (None, '10.0.0.1'),
])
def test_only_real_addresses_are_used(given, seen):
    environ = {'REMOTE_ADDR': '10.0.0.1', **({'HTTP_X_REAL_IP': given} if given else {})}
    ClientAddress(lambda received, _: None, 'X-Real-IP')(environ, None)
    assert environ['REMOTE_ADDR'] == seen
