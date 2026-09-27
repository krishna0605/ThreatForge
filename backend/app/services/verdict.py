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


def score_findings(findings: list[dict]) -> int:
    """0 to 100."""
    if not findings:
        return 0
    worst = min((f.get('severity') or 'info' for f in findings), key=WORST_FIRST.index)
    if worst == 'high' and len({f.get('check') for f in findings if f.get('severity') == 'high'}) > 1:
        return RANGES['critical'][0]
    low, high = RANGES[worst]
    sure = max(0.5 if f.get('confidence') is None else float(f['confidence'])
               for f in findings if (f.get('severity') or 'info') == worst)
    more = 2 * (sum(1 for f in findings if f.get('severity') in SERIOUS) - 1)
    return min(high, low + round((high - low) * min(max(sure, 0), 1)) + max(more, 0))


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
