import threading

import pytest

from app.services import whole_scan as module
from app.services.together import together


def test_answers_come_back_in_order():
    assert together(lambda: 'first', lambda: 'second', lambda: 'third') == ['first', 'second', 'third']
    assert together() == []


def test_questions_do_not_wait_for_each_other():
    both = threading.Barrier(2, timeout=5)  # opens only when two questions are open at once
    together(both.wait, both.wait)


def test_a_failed_question_is_not_hidden():
    def fail():
        raise ValueError('no answer')
    with pytest.raises(ValueError, match='no answer'):
        together(lambda: 1, fail)


def test_nothing_of_a_strangers_scan_is_returned(monkeypatch):
    def not_a_number(scan_id):
        raise ValueError('the database does not know such a number')
    monkeypatch.setattr(module, 'load_scan', lambda scan_id, user_id: None)
    monkeypatch.setattr(module, 'load_files', lambda scan_id: [{'filename': 'secret.txt'}])
    monkeypatch.setattr(module, 'load_findings', not_a_number)
    monkeypatch.setattr(module, 'indexed_model_output', lambda scan_id: None)
    assert module.whole_scan('theirs', 'me') is None
