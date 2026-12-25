"""One score and one verdict per scan, worked out in one place.

The worst finding picks the range, how sure the check was picks the place in it, and further
findings add a little. Many small findings can never add up to a worse range. The only step
up is when two different checks both report something serious.
"""
from .scan_checks import failed_checks

CLEAN, SUSPICIOUS, MALICIOUS, INCOMPLETE = 'clean', 'suspicious', 'malicious', 'incomplete'
VERDICTS = (CLEAN, SUSPICIOUS, MALICIOUS, INCOMPLETE)

RANGES = {
    'critical': (80, 100),
    'high': (55, 79),
    'medium': (30, 54),
    'low': (5, 29),
    'info': (0, 4),
}
WORST_FIRST = tuple(RANGES)
SERIOUS = ('critical', 'high', 'medium')


HALF_SURE = 0.5  # for checks that only know yes or no


def score_parts(findings: list[dict]) -> list[dict]:
    """The steps from nothing to the score. Their points add up to it."""
    if not findings:
        return []
    worst = min((f.get('severity') or 'info' for f in findings), key=WORST_FIRST.index)
    first = [f for f in findings if (f.get('severity') or 'info') == worst]
    low, high = RANGES[worst]
    if worst == 'high' and len({f.get('check') for f in first}) > 1:
        return [{'kind': 'two_checks', 'points': RANGES['critical'][0]}]

    surest = max(first, key=_sureness)
    parts = [
        {'kind': 'worst', 'points': low, 'severity': worst, 'title': surest.get('title')},
        {'kind': 'sure', 'points': round((high - low) * _sureness(surest)), 'share': _sureness(surest),
         'measured': surest.get('confidence') is not None},
    ]
    more = sum(1 for f in findings if f.get('severity') in SERIOUS) - 1
    if more > 0:
        parts.append({'kind': 'more', 'points': 2 * more, 'count': more})
    over = sum(part['points'] for part in parts) - high
    if over > 0:
        parts.append({'kind': 'limit', 'points': -over, 'limit': high})
    return parts


def _sureness(finding: dict) -> float:
    confidence = finding.get('confidence')
    return HALF_SURE if confidence is None else min(max(float(confidence), 0.0), 1.0)


def score_findings(findings: list[dict]) -> int:
    """0 to 100."""
    return sum(part['points'] for part in score_parts(findings))


def decide(findings: list[dict], checks: list[dict] | None = None) -> dict:
    """A scan that missed a check is never called clean."""
    score = score_findings(findings)
    complete = not failed_checks(checks)
    if score >= RANGES['critical'][0]:
        verdict = MALICIOUS
    elif score >= RANGES['medium'][0]:
        verdict = SUSPICIOUS
    else:
        verdict = CLEAN if complete else INCOMPLETE
    return {'score': score, 'verdict': verdict, 'complete': complete}


def level_of(score: int) -> str:
    """The name of the range a score falls in."""
    return next(name for name, (lowest, _) in RANGES.items() if score >= lowest)


def threat_level(result: dict) -> str:
    """The word used in notifications: how serious the score is, or how the scan ended."""
    level = level_of(result.get('score') or 0)
    return level if level in SERIOUS else result.get('verdict') or 'not rated'
