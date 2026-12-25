"""The checks a scan is made of, and how each one ended."""
import logging
import time
from typing import Any, Callable

logger = logging.getLogger('threatforge.scan_checks')

CLEAR = 'clear'            # ran and found nothing
FOUND = 'found'            # ran and found something
NOT_NEEDED = 'not_needed'  # does not apply to this file
OFF = 'off'                # switched off for this scan
FAILED = 'failed'          # should have run, but could not

NAMES = {
    'file': 'File details',
    'signature': 'Digital signature',
    'known_files': 'Known files',
    'entropy': 'Randomness',
    'program': 'Program structure',
    'rules': 'Detection rules',
    'malware': 'Malware model',
    'hidden_data': 'Hidden data',
    'network': 'Network traffic',
    'strings': 'Text inside the file',
}


class CheckFailed(Exception):
    """A check could not finish. The reason is shown to the person who started the scan."""

    def __init__(self, reason: str, can_retry: bool = True):
        super().__init__(reason)
        self.reason = reason
        self.can_retry = can_retry


class CheckNotNeeded(Exception):
    """There is nothing for this check to do."""


class CheckList:
    """Runs checks and remembers what happened to each. `on_progress` gets the state of every check so far."""

    def __init__(self, on_progress: Callable[[dict[str, str]], None] | None = None):
        self.checks: list[dict[str, Any]] = []
        self.findings: list[dict[str, Any]] = []
        self._on_progress = on_progress

    def skip(self, check_id: str, state: str, reason: str):
        self._add(check_id, state, reason)

    def run(self, check_id: str, work: Callable[[], tuple]) -> Any:
        """Run one check. `work` returns (result, findings, note)."""
        started = time.monotonic()
        try:
            result, findings, note = work()
        except CheckFailed as failure:
            self._add(check_id, FAILED, failure.reason, started, can_retry=failure.can_retry)
            return None
        except CheckNotNeeded as nothing_to_do:
            self._add(check_id, NOT_NEEDED, str(nothing_to_do))
            return None
        except Exception:
            logger.exception('The %s check stopped unexpectedly', check_id)
            self._add(check_id, FAILED, 'This check stopped unexpectedly.', started, can_retry=True)
            return None
        for finding in findings:
            finding['check'] = check_id
            finding['details'] = {**(finding.get('details') or {}), 'check': check_id}
        self.findings.extend(findings)
        self._add(check_id, FOUND if findings else CLEAR, note, started, result=result)
        return result

    def _add(self, check_id, state, reason, started=None, result=None, can_retry=False):
        self.checks.append({
            'id': check_id,
            'name': NAMES[check_id],
            'state': state,
            'reason': reason,
            'can_retry': can_retry,
            'ms': round((time.monotonic() - started) * 1000) if started is not None else None,
            'result': result,
        })
        if self._on_progress:
            try:
                self._on_progress({check['id']: check['state'] for check in self.checks})
            except Exception:
                logger.warning('The progress of a scan could not be stored', exc_info=True)

    def sort(self):
        """Checks may finish in any order, but are always shown in the same one."""
        order = list(NAMES)
        self.checks.sort(key=lambda check: order.index(check['id']))
        self.findings.sort(key=lambda finding: order.index(finding['check']))


def failed_checks(checks: list[dict] | None) -> list[dict]:
    return [check for check in checks or [] if check.get('state') == FAILED]
