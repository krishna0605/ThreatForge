"""Unit Tests — YARA Engine"""
import os
import pytest
from app.services.yara_engine import MAX_PLACES_PER_RULE, YaraEngine


@pytest.fixture
def engine():
    return YaraEngine()


VALID_YARA_RULE = """
rule TestRule {
    strings:
        $a = "test_string"
    condition:
        $a
}
"""

INVALID_YARA_RULE = """
rule BadRule {
    strings:
        $a = "test"
    condition:
        $b
}
"""


class TestValidateRule:
    """Tests for YaraEngine.validate_rule()"""

    def test_validate_valid_rule(self, engine):
        result = engine.validate_rule(VALID_YARA_RULE)
        assert result['valid'] is True

    def test_validate_invalid_rule(self, engine):
        result = engine.validate_rule(INVALID_YARA_RULE)
        assert result['valid'] is False

    def test_validate_syntax_error(self, engine):
        result = engine.validate_rule("this is not yara {{{")
        assert result['valid'] is False


class TestMatchFile:
    """Tests for YaraEngine.match_file()"""

    def test_match_file_with_match(self, engine, tmp_path):
        f = tmp_path / "target.bin"
        f.write_bytes(b'this contains test_string in it')

        rules = [{'name': 'TestRule', 'content': VALID_YARA_RULE}]
        matches = engine.match_file(str(f), rules)
        assert isinstance(matches, list)

    def test_match_file_no_match(self, engine, tmp_path):
        f = tmp_path / "clean.bin"
        f.write_bytes(b'\x00' * 100)

        rules = [{'name': 'TestRule', 'content': VALID_YARA_RULE}]
        matches = engine.match_file(str(f), rules)
        # Should return empty or no positive matches
        assert isinstance(matches, list)

    def test_one_broken_rule_does_not_switch_the_others_off(self, engine, tmp_path):
        f = tmp_path / "target.bin"
        f.write_bytes(b'this contains test_string in it')
        rules = [
            {'name': 'Broken', 'content': INVALID_YARA_RULE},
            {'id': 'rule-1', 'name': 'Good', 'content': VALID_YARA_RULE, 'severity': 'critical'},
            # Two rules may share a name.
            {'name': 'Good', 'content': VALID_YARA_RULE, 'severity': 'low'},
        ]
        matches, unreadable = engine.match_rules(rules, b'this contains test_string in it')

        assert unreadable == ['Broken']
        assert [(m['rule_id'], m['severity']) for m in matches] == [('rule-1', 'critical'), (None, 'low')]
        assert matches[0]['namespace'] == 'Good'
        assert matches[0]['matched_strings'][0]['data'] == b'test_string'.hex()

    def test_builtin_rules_name_their_own_severity(self, engine):
        content = 'rule A { meta: severity = "high" description = "Why" strings: $a = "marker" condition: $a }'
        rules = [{'name': 'Shipped', 'content': content, 'severity': 'low', 'is_builtin': True},
                 {'name': 'Own', 'content': content, 'severity': 'low', 'is_builtin': False}]
        found = [(m['severity'], m['description']) for m in engine.match_rules(rules, b'marker')[0]]
        assert found == [('high', 'Why'), ('low', 'Why')]

    def test_only_broken_rules(self, engine):
        assert engine.match_rules([{'name': 'Broken', 'content': INVALID_YARA_RULE}], b'test data') == ([], ['Broken'])

    def test_places_in_the_file_are_limited(self, engine):
        [match], _ = engine.match_rules([{'name': 'Many', 'content': VALID_YARA_RULE}], b'test_string ' * 200)
        assert len(match['matched_strings']) == MAX_PLACES_PER_RULE

    def test_a_rule_cannot_read_other_files(self, engine, tmp_path):
        other = tmp_path / "other.yar"
        other.write_text(VALID_YARA_RULE)
        rule = f'include "{other.as_posix()}"'
        assert engine.validate_rule(rule)['valid'] is False
        assert engine.match_rules([{'name': 'Include', 'content': rule}], b'test_string') == ([], ['Include'])

    def test_the_same_rules_are_prepared_once(self, engine, monkeypatch):
        prepared = []
        compiling = module.yara.compile
        monkeypatch.setattr(module, '_compile', lambda sources: prepared.append(1) or compiling(sources=sources))
        module._compiled.cache_clear()
        rules = [{'name': 'First name', 'content': VALID_YARA_RULE, 'severity': 'low'}]
        engine.match_rules(rules, b'test_string')
        # Name and level may change without preparing the rules again, the contents may not.
        [match], _ = engine.match_rules([{**rules[0], 'name': 'Second name', 'severity': 'high'}], b'test_string')
        assert (match['namespace'], match['severity'], len(prepared)) == ('Second name', 'high', 1)
        engine.match_rules([{**rules[0], 'content': VALID_YARA_RULE + ' '}], b'')
        assert len(prepared) == 2


class TestWritingRules:
    """What someone sees while they write a rule."""

    @pytest.mark.parametrize('content, line, message', [
        (INVALID_YARA_RULE, 6, 'Undefined string "$b"'),
        ('rule a {\n condition:\n}', 3, "Syntax error, unexpected '}'"),
        ('// nothing yet', None, 'There is no rule in this text.'),
    ])
    def test_mistakes_name_their_line(self, engine, content, line, message):
        answer = engine.validate_rule(content)
        assert (answer['valid'], answer['errors']) == (False, [{'line': line, 'message': message}])

    def test_names_and_slow_patterns_are_reported(self, engine):
        answer = engine.validate_rule('rule a {\n strings:\n $a = /.*x/\n condition: $a\n}\nrule b { condition: true }')
        assert (answer['valid'], answer['names']) == (True, ['a', 'b'])
        assert {warning['line'] for warning in answer['warnings']} == {3}

    def test_trying_a_rule_shows_where_it_matches(self, engine):
        found = engine.try_rule(VALID_YARA_RULE, b'a test_string here')
        assert found == [{'rule_name': 'TestRule', 'places': [
            {'offset': 2, 'identifier': '$a', 'data': b'test_string'.hex()}]}]
        assert engine.try_rule(VALID_YARA_RULE, b'nothing') == []
