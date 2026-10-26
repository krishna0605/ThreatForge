"""Flaws in software that attackers are known to use, from the public catalog of CISA.

CISA is the cybersecurity agency of the United States. The catalog needs no account and may be reused freely.
"""
import logging
import threading
import time

import requests

logger = logging.getLogger('threatforge.known_attacks')

ADDRESS = 'https://raw.githubusercontent.com/cisagov/kev-data/main/known_exploited_vulnerabilities.json'
SOURCE = {
    'name': 'CISA Known Exploited Vulnerabilities',
    'url': 'https://www.cisa.gov/known-exploited-vulnerabilities-catalog',
}
KEEP_SECONDS = 6 * 60 * 60
RETRY_SECONDS = 5 * 60

_lock = threading.Lock()
_kept = {'entries': [], 'published': None, 'refresh_at': 0.0}


def _product(maker: str, name: str) -> str:
    """Maker and product. Many products already carry the name of their maker."""
    return name if name.lower().startswith(maker.lower()) else f'{maker} {name}'.strip()


def _entry(row: dict) -> dict:
    return {
        'id': row['cveID'],
        'title': row.get('vulnerabilityName') or row['cveID'],
        'product': _product(row.get('vendorProject') or '', row.get('product') or ''),
        'description': row.get('shortDescription'),
        'action': row.get('requiredAction'),
        'added': row['dateAdded'],
        'ransomware': row.get('knownRansomwareCampaignUse') == 'Known',
        'url': f"https://nvd.nist.gov/vuln/detail/{row['cveID']}",
    }


def _catalog() -> dict:
    """The catalog, read again every few hours. An old copy is better than none."""
    with _lock:
        if time.monotonic() >= _kept['refresh_at']:
            try:
                answer = requests.get(ADDRESS, timeout=15)
                answer.raise_for_status()
                catalog = answer.json()
                entries = [_entry(row) for row in catalog['vulnerabilities']]
                entries.sort(key=lambda entry: entry['added'], reverse=True)
                _kept.update(entries=entries, published=catalog.get('dateReleased'),
                             refresh_at=time.monotonic() + KEEP_SECONDS)
            except (requests.RequestException, ValueError, KeyError, TypeError):
                logger.exception('Could not read the catalog of known attacks')
                _kept['refresh_at'] = time.monotonic() + RETRY_SECONDS
        return dict(_kept)


def find(text: str = '', ransomware: bool = False, page: int = 1, per_page: int = 20) -> dict | None:
    """One page of the catalog, newest first, or None when it was never reachable."""
    catalog = _catalog()
    if not catalog['entries']:
        return None
    words = text.lower().split()
    found = [
        entry for entry in catalog['entries']
        if (entry['ransomware'] or not ransomware)
        and all(word in f"{entry['id']} {entry['product']} {entry['title']}".lower() for word in words)
    ]
    start = (page - 1) * per_page
    return {
        'entries': found[start:start + per_page],
        'total': len(found),
        'catalog_total': len(catalog['entries']),
        'published': catalog['published'],
        'source': SOURCE,
    }
