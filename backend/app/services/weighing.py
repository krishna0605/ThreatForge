"""What the checks say about each other.

Packed code alone proves little: many honest programs are packed to make them smaller. So it
counts together with two other answers: whether somebody vouches for the program, and what the
malware model says. All signs of packing count as one.
"""
from .scan_checks import CLEAR

PACKED, PACKER_RULES = 'packed_sections', 'packer'
# What the model calls malicious stays critical, whatever a list says.
STEP_DOWN = {'high': 'medium', 'medium': 'low'}


def weigh(checks: list[dict], findings: list[dict]) -> None:
    """Changes the findings in place, before the score is worked out."""
    results = {check['id']: check for check in checks}
    signature = (results.get('signature') or {}).get('result') or {}
    listed = (results.get('known_files') or {}).get('result') or {}
    model_is_calm = (results.get('malware') or {}).get('state') == CLEAR

    signed = signature.get('state') == 'genuine' and not signature.get('not_covered')
    software = None if listed.get('malware') else listed.get('software')
    vouched = None
    if signed:
        vouched = f"The signature of {signature.get('signer') or 'the publisher'} is genuine"
    elif software:
        vouched = f"The {software['list']} knows exactly this file"

    _count_packing_once(findings, vouched, model_is_calm)
    for finding in findings:
        if finding['check'] == 'malware' and software and finding['severity'] in STEP_DOWN:
            finding['severity'] = STEP_DOWN[finding['severity']]
            _explain(finding, f"The {software['list']} knows exactly this file, so the doubt counts less.")
        elif finding['check'] == 'known_files':
            _weigh_known_malware(finding, vouched if signed and not signature.get('withdrawn_at') else None,
                                 (listed.get('malware') or {}).get('published'))


def _weigh_known_malware(finding: dict, signed: str | None, published: bool | None) -> None:
    """Such lists also hold honest files that were seen together with malware."""
    both = 'the list also names it as part of published software'
    if signed and published:
        finding.update(severity='low', confidence=0.5)
        _explain(finding, f'{signed}, and {both}. Malware often brings ordinary files like this along.')
    elif signed:
        finding.update(severity='medium', confidence=0.5)
        _explain(finding, f'{signed}, so the list may be wrong.')
    elif published:
        finding.update(severity='high', confidence=0.5)
        _explain(finding, f'But {both}, so one of the two may be wrong.')


def is_packing(finding: dict) -> bool:
    """Rules that people wrote themselves always count the way they set them."""
    details = finding['details']
    match = details.get('match') or {}
    return bool(details.get(PACKED)) or (match.get('category') == PACKER_RULES and not match.get('own'))


def _count_packing_once(findings: list[dict], vouched: str | None, model_is_calm: bool) -> None:
    signs = [finding for finding in findings if is_packing(finding)]
    if not signs:
        return
    # The code itself says most about it. A rule for a packer sees the same thing again.
    main = next((finding for finding in signs if finding['details'].get(PACKED)), signs[0])
    for other in signs:
        if other is not main:
            other.update(severity='low', confidence=0.3)
            _explain(other, 'It counts only once, together with the packed code.')
    if model_is_calm and vouched:
        main.update(severity='low', confidence=0.4)
        _explain(main, f'{vouched}, and the malware model sees nothing unusual, so this is only a small sign.')
    elif model_is_calm:
        main.update(severity='medium', confidence=0.5)
        _explain(main, 'The malware model sees nothing unusual, but nobody vouches for this program.')


def _explain(finding: dict, why: str) -> None:
    finding['description'] = f"{finding['description'].rstrip('.')}. {why}"
