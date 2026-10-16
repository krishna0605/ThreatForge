"""The list of networks a person allows sign-ins and API keys to come from."""
import ipaddress

from ..supabase_client import supabase


def networks(user_id: str) -> list[dict]:
    return supabase.table('ip_whitelist').select('id, cidr_range, label, created_at') \
        .eq('user_id', user_id).order('created_at', desc=True).execute().data or []


def is_on(user_id: str) -> bool:
    rows = supabase.table('security_preferences').select('ip_whitelist_enabled') \
        .eq('user_id', user_id).limit(1).execute().data
    return bool(rows and rows[0].get('ip_whitelist_enabled'))


def covers(entries: list[dict], address: str | None) -> bool:
    try:
        visitor = ipaddress.ip_address(address or '')
    except ValueError:
        return False
    visitor = getattr(visitor, 'ipv4_mapped', None) or visitor
    for entry in entries:
        network = ipaddress.ip_network(entry['cidr_range'], strict=False)
        if visitor.version == network.version and visitor in network:
            return True
    return False


def refuses(user_id: str, address: str | None) -> bool:
    return is_on(user_id) and not covers(networks(user_id), address)
