"""Every check says how it ended, and a failed one never stops the others."""
from app.services.scan_checks import CheckFailed, CheckList, CheckNotNeeded, failed_checks


def _raise(error):
    raise error


def test_states_of_checks():
    checks = CheckList()
    checks.run('file', lambda: ({'size': 1}, [], 'Read.'))
    checks.run('rules', lambda: ({}, [{'severity': 'high'}], '1 rule matched.'))
    checks.run('strings', lambda: _raise(CheckNotNeeded('Nothing to do.')))
    checks.run('malware', lambda: _raise(CheckFailed('The service is asleep.')))
    checks.run('network', lambda: _raise(CheckFailed('Unknown format.', can_retry=False)))
    checks.skip('hidden_data', 'off', 'Switched off for this scan.')

    states = {check['id']: (check['state'], check['can_retry']) for check in checks.checks}
    assert states == {
        'file': ('clear', False),
        'rules': ('found', False),
        'strings': ('not_needed', False),
        'malware': ('failed', True),
        'network': ('failed', False),
        'hidden_data': ('off', False),
    }
    assert checks.findings == [{'severity': 'high', 'check': 'rules', 'details': {'check': 'rules'}}]
    assert [check['id'] for check in failed_checks(checks.checks)] == ['malware', 'network']


def test_an_unexpected_error_stays_private():
    checks = CheckList()
    assert checks.run('program', lambda: _raise(ValueError('C:/secret/path'))) is None
    assert checks.checks[0]['state'] == 'failed'
    assert 'secret' not in checks.checks[0]['reason']
