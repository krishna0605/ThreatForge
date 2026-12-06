"""The public catalog of attacks, and what was found in the person's own files."""
from unittest.mock import MagicMock

import pytest
import requests

from app.services import known_attacks, places
from tests.conftest import TEST_USER_ID
from tests.fake_supabase import FakeSupabase

CATALOG = {'dateReleased': '2026-12-23T17:48:01Z', 'vulnerabilities': [
    {'cveID': 'CVE-2025-1', 'vendorProject': 'Acme', 'product': 'Mail Server', 'vulnerabilityName': 'Old flaw',
     'dateAdded': '2025-01-01', 'knownRansomwareCampaignUse': 'Known'},
    {'cveID': 'CVE-2026-2', 'vendorProject': 'Acme', 'product': 'Router', 'vulnerabilityName': 'New flaw',
     'dateAdded': '2026-12-20', 'knownRansomwareCampaignUse': 'Unknown'},
]}


@pytest.fixture
def catalog(monkeypatch):
    monkeypatch.setattr(known_attacks, '_kept', {'entries': [], 'published': None, 'refresh_at': 0.0})
    get = MagicMock(return_value=MagicMock(json=lambda: CATALOG))
    monkeypatch.setattr(known_attacks.requests, 'get', get)
    return get


@pytest.mark.parametrize('path', ['attacks', 'findings', 'places'])
def test_threat_pages_need_a_signed_in_person(client, path):
    assert client.get(f'/api/threats/{path}').status_code == 401


@pytest.mark.parametrize('query, found', [
    ('', ['CVE-2026-2', 'CVE-2025-1']), ('?q=acme mail', ['CVE-2025-1']), ('?q=cve-2026', ['CVE-2026-2']),
    ('?ransomware=true', ['CVE-2025-1']), ('?per_page=1&page=2', ['CVE-2025-1']), ('?q=nothing', []),
])
def test_attacks_can_be_searched(client, auth_headers, catalog, query, found):
    answer = client.get(f'/api/threats/attacks{query}', headers=auth_headers).get_json()
    assert [entry['id'] for entry in answer['entries']] == found
    assert (answer['catalog_total'], answer['published']) == (2, CATALOG['dateReleased'])


def test_the_catalog_is_kept_and_survives_an_outage(client, auth_headers, catalog):
    for _ in range(3):
        client.get('/api/threats/attacks', headers=auth_headers)
    assert catalog.call_count == 1
    known_attacks._kept['refresh_at'] = 0.0
    catalog.side_effect = requests.ConnectionError('down')
    assert client.get('/api/threats/attacks', headers=auth_headers).get_json()['total'] == 2


def test_an_unreachable_catalog_is_not_shown_as_empty(client, auth_headers, catalog):
    catalog.side_effect = requests.ConnectionError('down')
    assert client.get('/api/threats/attacks', headers=auth_headers).status_code == 503


@pytest.mark.parametrize('maker, name, shown', [
    ('Apple', 'iOS', 'Apple iOS'), ('Acronis', 'Acronis Backup', 'Acronis Backup'), ('', 'Router', 'Router'),
])
def test_the_maker_is_named_once(maker, name, shown):
    assert known_attacks._product(maker, name) == shown


def finding(number, scan_id, finding_type, severity='low', **details):
    return {'id': str(number), 'scan_id': scan_id, 'finding_type': finding_type, 'severity': severity,
            'title': f'Finding {number}', 'details': details, 'detected_at': f'2026-12-0{number}T10:00:00+00:00'}


@pytest.fixture
def database(monkeypatch):
    fake = FakeSupabase(
        scans=[{'id': 'one', 'user_id': TEST_USER_ID}, {'id': 'two', 'user_id': TEST_USER_ID},
               {'id': 'other', 'user_id': 'someone else'}],
        findings=[
            finding(1, 'one', 'strings', strings={'ips': ['2.5.4.3', '8.8.8.8', '192.168.0.1', '999.1.1.1']}),
            finding(2, 'two', 'network', 'medium', network_analysis={'top_dst_ips': [{'ip': '8.8.8.8'}, {'ip': '1.0.16.1'}]}),
            finding(3, 'two', 'entropy', 'high', note='9.9.9.9 is not an address here'),
            finding(4, 'other', 'strings', 'critical', strings={'ips': ['5.5.5.5']}),
        ])
    monkeypatch.setattr(places, 'supabase', fake)
    return fake


def test_addresses_are_grouped_by_country(client, auth_headers, database):
    answer = client.get('/api/threats/places', headers=auth_headers).get_json()
    assert (answer['address_count'], answer['file_count']) == (2, 2)
    by_code = {country['code']: country['addresses'] for country in answer['countries']}
    assert [(item['address'], item['file_count']) for item in by_code['US']] == [('8.8.8.8', 2)]
    assert '5.5.5.5' not in str(answer) and '192.168' not in str(answer)


def test_both_sides_of_an_attack_are_on_the_map(client, auth_headers, database):
    pattern = {'title': '1.0.16.1 tried 400 ports of 8.8.4.4', 'from': ['1.0.16.1'], 'to': ['8.8.4.4']}
    database.tables['findings'].append(finding(5, 'two', 'network', 'high', pattern=pattern))
    answer = client.get('/api/threats/places', headers=auth_headers).get_json()
    assert {'1.0.16.1', '8.8.4.4'} <= {item['address'] for country in answer['countries'] for item in country['addresses']}


def test_only_serious_findings_in_own_files_are_listed(client, auth_headers, database):
    answer = client.get('/api/threats/findings', headers=auth_headers).get_json()['findings']
    assert [(row['id'], row['severity']) for row in answer] == [('3', 'high'), ('2', 'medium')]


def test_the_newest_hundred_findings_are_listed(client, auth_headers, database):
    database.tables['findings'] = [{**finding(1, 'one', 'entropy', 'high'), 'id': str(number)} for number in range(130)]
    assert len(client.get('/api/threats/findings', headers=auth_headers).get_json()['findings']) == 100
