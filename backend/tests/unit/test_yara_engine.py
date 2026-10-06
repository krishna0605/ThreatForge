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

        assert engine.compile_rules_from_sources(rules) == ['Broken']
        matches = engine.match_file(str(f))

        assert [(m['rule_id'], m['severity']) for m in matches] == [('rule-1', 'critical'), (None, 'low')]
        assert matches[0]['namespace'] == 'Good'
        assert matches[0]['matched_strings'][0]['data'] == b'test_string'.hex()

    def test_builtin_rules_name_their_own_severity(self, engine, tmp_path):
        f = tmp_path / "target.bin"
        f.write_bytes(b'marker')
        content = 'rule A { meta: severity = "high" description = "Why" strings: $a = "marker" condition: $a }'
        rules = [{'name': 'Shipped', 'content': content, 'severity': 'low', 'is_builtin': True},
                 {'name': 'Own', 'content': content, 'severity': 'low', 'is_builtin': False}]
        found = [(m['severity'], m['description']) for m in engine.match_file(str(f), rules)]
        assert found == [('high', 'Why'), ('low', 'Why')]

    def test_only_broken_rules(self, engine, tmp_path):
        f = tmp_path / "target.bin"
        f.write_bytes(b'test data')
        rules = [{'name': 'Broken', 'content': INVALID_YARA_RULE}]
        assert engine.compile_rules_from_sources(rules) == ['Broken']
        assert engine.match_file(str(f), rules) == []

    def test_places_in_the_file_are_limited(self, engine, tmp_path):
        f = tmp_path / "target.bin"
        f.write_bytes(b'test_string ' * 200)
        match = engine.match_file(str(f), [{'name': 'Many', 'content': VALID_YARA_RULE}])[0]
        assert len(match['matched_strings']) == MAX_PLACES_PER_RULE

    def test_a_rule_cannot_read_other_files(self, engine, tmp_path):
        other = tmp_path / "other.yar"
        other.write_text(VALID_YARA_RULE)
        rule = f'include "{other.as_posix()}"'
        assert engine.validate_rule(rule)['valid'] is False
        assert engine.compile_rules_from_sources([{'name': 'Include', 'content': rule}]) == ['Include']


class TestConvenienceMethods:
    """Tests for convenience wrapper methods."""

    def test_engine_instantiation(self, engine):
        assert engine is not None

    def test_validate_returns_dict(self, engine):
        result = engine.validate_rule(VALID_YARA_RULE)
        assert isinstance(result, dict)
        assert 'valid' in result
