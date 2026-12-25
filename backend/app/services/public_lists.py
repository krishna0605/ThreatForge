"""Small downloads from public lists on the internet.

A scan never depends on them. When a list does not answer, the scan goes on without it.
"""
import ipaddress
import os
import socket
import threading
import time
from typing import Any, Callable
from urllib.parse import urlsplit

import requests

AGENT = 'ThreatForge (open source file scanner)'
TIMEOUT = (3, 5)  # seconds to connect, and between two parts of an answer
LONGEST_SECONDS = 12
MOST_KEPT = 300


class ListUnavailable(Exception):
    """The list did not answer, or not in the form that was expected."""


def allowed() -> bool:
    """ONLINE_LISTS=off keeps a server from asking anyone."""
    return os.environ.get('ONLINE_LISTS', 'on').lower() not in ('off', 'false', '0', 'no')


def fetch(url: str, limit: int) -> bytes | None:
    """What is stored at a public address, or None when there is nothing."""
    parts = urlsplit(url)
    if parts.scheme not in ('http', 'https') or not _is_public(parts.hostname):
        raise ListUnavailable('not a public address')
    ends = time.monotonic() + LONGEST_SECONDS
    try:
        with requests.get(url, headers={'User-Agent': AGENT}, timeout=TIMEOUT, stream=True,
                          allow_redirects=False) as answer:
            if answer.status_code == 404:
                return None
            if answer.status_code != 200:
                raise ListUnavailable(f'answered with {answer.status_code}')
            data = bytearray()
            for part in answer.iter_content(1 << 16):
                data += part
                if len(data) > limit or time.monotonic() > ends:
                    raise ListUnavailable('too large or too slow')
            return bytes(data)
    except requests.RequestException as error:
        raise ListUnavailable(type(error).__name__) from error


def _is_public(host: str | None) -> bool:
    """Addresses can come out of a file, so they must never lead into the own network."""
    if not host:
        return False
    try:
        found = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError):
        return False
    return bool(found) and all(ipaddress.ip_address(entry[4][0]).is_global for entry in found)


_kept: dict[str, tuple[float, Any]] = {}
_lock = threading.Lock()


def remembered(key: str, seconds: float, work: Callable[[], Any]) -> Any:
    """The answer of `work`, asked for again only after some time. Failures are not kept."""
    found = _kept.get(key)
    if found and found[0] > time.monotonic():
        return found[1]
    answer = work()
    with _lock:
        while len(_kept) >= MOST_KEPT:
            _kept.pop(next(iter(_kept)))
        _kept[key] = (time.monotonic() + seconds, answer)
    return answer


def forget_all():
    _kept.clear()
