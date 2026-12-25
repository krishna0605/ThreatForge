"""What packed code counts for, depending on the signature, the public lists and the malware model."""
import pytest

from app.services.verdict import decide
from app.services.weighing import weigh

GENUINE = {'state': 'genuine', 'signer': 'Example Ltd'}
SOFTWARE = {'software': {'list': 'Windows package catalog'}, 'malware': None}


def packed():
    return {'check': 'program', 'severity': 'high', 'title': 'Packed code in section UPX1', 'description': 'It is packed.',
            'details': {'packed_sections': [{'name': 'UPX1'}]}}


def rule(category='packer', own=False, severity='medium'):
    return {'check': 'rules', 'severity': severity, 'title': 'Rule', 'description': 'Packed.',
            'details': {'match': {'category': category, 'own': own}}}


def model(severity, confidence):
    return {'check': 'malware', 'severity': severity, 'confidence': confidence, 'title': 'Resembles malware',
            'description': 'Rated 70.', 'details': {}}


def result(findings, signature=None, listed=None, model_state='clear'):
    weigh([{'id': 'signature', 'result': signature}, {'id': 'known_files', 'result': listed},
           {'id': 'malware', 'state': model_state}], findings)
    return decide(findings)


@pytest.mark.parametrize('signature,listed,model_state,score,verdict', [
    (GENUINE, None, 'clear', 15, 'clean'),
    (None, SOFTWARE, 'clear', 15, 'clean'),
    ({'state': 'none'}, None, 'clear', 42, 'suspicious'),
    ({'state': 'unknown', 'signer': 'Anyone'}, None, 'clear', 42, 'suspicious'),
    ({**GENUINE, 'not_covered': 900}, None, 'clear', 42, 'suspicious'),
    (None, {**SOFTWARE, 'malware': {'list': 'x'}}, 'clear', 42, 'suspicious'),
    (None, None, 'failed', 67, 'suspicious'),
    (GENUINE, None, 'off', 67, 'suspicious'),
    (GENUINE, SOFTWARE, 'found', 67, 'suspicious'),
])
def test_packed_code(signature, listed, model_state, score, verdict):
    assert result([packed()], signature, listed, model_state) == {'score': score, 'verdict': verdict, 'complete': True}


def test_packing_counts_once():
    for signature, score in ((GENUINE, 15), (None, 42)):
        findings = [packed(), rule()]
        assert result(findings, signature)['score'] == score
        assert 'only once' in findings[1]['description']


def test_a_packer_rule_alone():
    assert result([rule()], GENUINE)['score'] == 15
    assert result([rule()])['score'] == 42


def test_a_signature_excuses_nothing_else():
    assert result([rule('malware', severity='critical')], GENUINE)['verdict'] == 'malicious'
    assert result([rule('packer', own=True, severity='high')], GENUINE)['score'] == 67
    assert result([model('high', 0.7)], GENUINE, model_state='found')['score'] == 72


def test_a_known_file_lowers_the_doubt_of_the_model_by_one_step():
    assert result([model('high', 0.7)], None, SOFTWARE, 'found')['verdict'] == 'suspicious'
    assert result([model('medium', 0.52)], None, SOFTWARE, 'found')['verdict'] == 'clean'
    assert result([model('critical', 0.9)], None, SOFTWARE, 'found')['verdict'] == 'malicious'


def test_a_file_on_the_malware_list():
    def known():
        return {'check': 'known_files', 'severity': 'critical', 'confidence': 0.7, 'title': 'Known as malware',
                'description': 'Listed.', 'details': {}}
    assert result([known()])['score'] == 94
    # Honest files end up on such lists too.
    both = {'malware': {'list': 'x', 'published': True}, 'software': None}
    for signature, listed, score, verdict in (
            (GENUINE, None, 42, 'suspicious'), (GENUINE, both, 17, 'clean'), (None, both, 67, 'suspicious'),
            ({**GENUINE, 'withdrawn_at': '2026-12-01'}, None, 94, 'malicious')):
        findings = [known()]
        answer = result(findings, signature, listed)
        assert (answer['score'], answer['verdict']) == (score, verdict)
