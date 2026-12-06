"""Where the internet addresses in a person's files belong to."""
import ipaddress
import re
from functools import lru_cache

from ip3country import CountryLookup

from ..supabase_client import supabase
from .file_analyzer import NOT_AN_ADDRESS

MOST_FINDINGS = 1000
MOST_FILES_SHOWN = 5
ADDRESS = re.compile(r'(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])')


@lru_cache(maxsize=1)
def _countries() -> CountryLookup:
    return CountryLookup()


def _addresses(details: dict | None) -> set[str]:
    """Every address in the evidence of a finding, whether from text or from captured traffic."""
    details = details or {}
    in_text = [address for address in (details.get('strings') or {}).get('ips') or []
               if not NOT_AN_ADDRESS.fullmatch(address)]
    pattern = details.get('pattern') or {}
    # The last two are from scans that an earlier version made.
    in_traffic = [pattern.get('from'), pattern.get('to'), details.get('network_analysis'), details.get('iocs')]
    return set(ADDRESS.findall(str([in_text, in_traffic])))


def _is_public(address: str) -> bool:
    try:
        return ipaddress.ip_address(address).is_global
    except ValueError:
        return False


def places(user_id: str) -> dict:
    """Countries with the addresses that belong to them, the most common country first."""
    rows = supabase.table('findings') \
        .select('scan_id, details, scan_files(filename), scans!inner(user_id)') \
        .eq('scans.user_id', user_id).in_('finding_type', ['strings', 'network']) \
        .order('detected_at', desc=True).limit(MOST_FINDINGS).execute().data or []

    files_by_address: dict[str, dict[str, str]] = {}
    for row in rows:
        file = row.get('scan_files') or {}
        for address in _addresses(row.get('details')):
            if _is_public(address):
                files_by_address.setdefault(address, {})[row['scan_id']] = file.get('filename') or 'A file'

    countries: dict[str | None, list[dict]] = {}
    for address, files in files_by_address.items():
        countries.setdefault(_countries().lookupStr(address), []).append({
            'address': address,
            'files': [{'scan_id': scan_id, 'filename': name} for scan_id, name in files.items()][:MOST_FILES_SHOWN],
            'file_count': len(files),
        })
    for addresses in countries.values():
        addresses.sort(key=lambda item: (-item['file_count'], item['address']))
    unknown = countries.pop(None, [])
    return {
        'countries': sorted(({'code': code, 'addresses': found} for code, found in countries.items()),
                            key=lambda item: (-len(item['addresses']), item['code'])),
        'unknown': unknown,
        'address_count': len(files_by_address),
        'file_count': len({scan_id for files in files_by_address.values() for scan_id in files}),
    }


def recent_findings(user_id: str, limit: int = 100) -> list[dict]:
    """The latest serious findings across all files."""
    rows = supabase.table('findings') \
        .select('id, scan_id, severity, title, description, detected_at, scan_files(filename), scans!inner(user_id)') \
        .eq('scans.user_id', user_id).in_('severity', ['critical', 'high', 'medium']) \
        .order('detected_at', desc=True).limit(limit).execute().data or []
    return [{
        **{name: row.get(name) for name in ('id', 'scan_id', 'severity', 'title', 'description', 'detected_at')},
        'filename': (row.get('scan_files') or {}).get('filename'),
    } for row in rows]
