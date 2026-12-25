"""One score and one verdict, worked out in one place."""
import pytest

from app.services.verdict import decide, level_of, score_findings, score_parts

FAILED = [{'id': 'malware', 'state': 'failed'}]


def finding(severity, confidence=None, check='rules'):
    return {'severity': severity, 'confidence': confidence, 'check': check}


@pytest.mark.parametrize("findings,score,verdict", [
    ([], 0, 'clean'),
    ([finding('info')], 2, 'clean'),
    ([finding('low', 1.0)], 29, 'clean'),
    ([finding('medium', 0)], 30, 'suspicious'),
    ([finding('high', 1.0)], 79, 'suspicious'),
    ([finding('critical', 0)], 80, 'malicious'),
])
def test_score_and_verdict(findings, score, verdict):
    assert decide(findings, []) == {'score': score, 'verdict': verdict, 'complete': True}


def test_many_small_findings_stay_small():
    assert decide([finding('low', 1.0)] * 40, [])['verdict'] == 'clean'
    assert score_findings([finding('medium', 1.0)] * 40) == 54


def test_two_checks_that_agree_count_as_malicious():
    two_checks = [finding('high', check='rules'), finding('high', check='program')]
    same_check = [finding('high', check='rules'), finding('high', check='rules')]
    assert decide(two_checks, [])['verdict'] == 'malicious'
    assert decide(same_check, [])['verdict'] == 'suspicious'


@pytest.mark.parametrize("findings,parts", [
    ([], []),
    ([finding('medium')], [('worst', 30), ('sure', 12)]),
    ([finding('high', 0.7), finding('low')], [('worst', 55), ('sure', 17)]),
    ([finding('high', 0.7), finding('medium'), finding('medium')], [('worst', 55), ('sure', 17), ('more', 4)]),
    ([finding('medium', 1.0)] * 3, [('worst', 30), ('sure', 24), ('more', 4), ('limit', -4)]),
    ([finding('high'), finding('high', check='program')], [('two_checks', 80)]),
])
def test_the_steps_add_up_to_the_score(findings, parts):
    steps = score_parts(findings)
    assert [(step['kind'], step['points']) for step in steps] == parts
    assert sum(step['points'] for step in steps) == decide(findings)['score']


def test_the_steps_name_the_surest_of_the_worst_findings():
    steps = score_parts([{**finding('high', 0.6), 'title': 'A'}, {**finding('high', 0.9), 'title': 'B'}])
    assert (steps[0]['title'], steps[1]['share'], steps[1]['measured']) == ('B', 0.9, True)
    assert score_parts([finding('high')])[1]['measured'] is False


def test_a_missed_check_is_never_clean():
    assert decide([], FAILED) == {'score': 0, 'verdict': 'incomplete', 'complete': False}
    assert decide([finding('low')], FAILED)['verdict'] == 'incomplete'


def test_a_missed_check_does_not_hide_a_bad_result():
    assert decide([finding('critical')], FAILED) == {'score': 90, 'verdict': 'malicious', 'complete': False}


@pytest.mark.parametrize("score,level", [
    (0, 'info'), (5, 'low'), (29, 'low'), (30, 'medium'), (55, 'high'), (80, 'critical'), (100, 'critical'),
])
def test_level_of_a_score(score, level):
    assert level_of(score) == level
