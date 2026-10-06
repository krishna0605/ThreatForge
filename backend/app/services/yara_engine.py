"""YARA Rule Engine Service"""

import re

from itertools import islice
from typing import List, Dict, Any

try:
    import yara
    YARA_AVAILABLE = True
except ImportError:
    YARA_AVAILABLE = False

MATCH_TIMEOUT_SECONDS = 60
MAX_PLACES_PER_RULE = 50


class YaraEngine:
    """Compile and match YARA rules against files."""

    def __init__(self, rules_directory: str = None):
        self.rules_directory = rules_directory
        self.compiled_rules = None
        self.rules_by_namespace = {}

    def compile_rules_from_sources(self, rules_list: List[Dict[str, str]]) -> List[str]:
        """Compile {name, content, severity} rules and return the names of those that cannot be read.

        One broken rule must not switch the others off, so when the whole set does not
        compile, each rule is tried on its own and only the readable ones are kept.
        """
        self.compiled_rules = None
        self.rules_by_namespace = {f'rule_{number}': rule for number, rule in enumerate(rules_list)}
        sources = {namespace: rule['content'] for namespace, rule in self.rules_by_namespace.items()}
        if not sources:
            return []
        try:
            self.compiled_rules = self._compile(sources)
            return []
        except yara.Error:
            pass

        readable, unreadable = {}, []
        for namespace, content in sources.items():
            try:
                self._compile({namespace: content})
                readable[namespace] = content
            except yara.Error:
                unreadable.append(self.rules_by_namespace[namespace].get('name') or 'Unnamed rule')
        if readable:
            self.compiled_rules = self._compile(readable)
        return unreadable

    @staticmethod
    def _compile(sources: Dict[str, str]):
        # Rules are written by users, so they may not read other files on the server.
        return yara.compile(sources=sources, includes=False)

    def match_file(self, file_path: str, rules_list: List[Dict[str, str]] = None) -> List[Dict[str, Any]]:
        """Match a file against the given rules, or against the ones compiled before.

        Raises yara.Error when the file cannot be checked.
        """
        if not YARA_AVAILABLE:
            return self._fallback_match(file_path, rules_list or [])

        if rules_list:
            self.compile_rules_from_sources(rules_list)
        if not self.compiled_rules:
            return []

        results = []
        for match in self.compiled_rules.match(file_path, timeout=MATCH_TIMEOUT_SECONDS):
            rule = self.rules_by_namespace.get(match.namespace, {})
            places = (
                {
                    'offset': instance.offset,
                    'identifier': string.identifier,
                    'data': instance.matched_data.hex()[:100],
                }
                for string in match.strings for instance in string.instances
            )
            results.append({
                'rule_name': match.rule,
                'rule_id': rule.get('id'),
                'namespace': rule.get('name', match.namespace),
                # One built-in entry holds several rules, and each names its own severity.
                'severity': match.meta.get('severity') if rule.get('is_builtin') else rule.get('severity'),
                'description': match.meta.get('description'),
                'category': rule.get('category'),
                'tags': list(match.tags),
                'matched_strings': list(islice(places, MAX_PLACES_PER_RULE)),
            })
        return results

    def validate_rule(self, rule_content: str) -> Dict[str, Any]:
        """Validate YARA rule syntax."""
        if not YARA_AVAILABLE:
            return self._fallback_validate(rule_content)

        try:
            yara.compile(source=rule_content, includes=False)
            return {'valid': True, 'errors': []}
        except yara.SyntaxError as e:
            return {'valid': False, 'errors': [str(e)]}
        except Exception as e:
            return {'valid': False, 'errors': [f'Unexpected error: {str(e)}']}

    def test_rule(self, rule_content: str, file_path: str) -> List[Dict[str, Any]]:
        """Test a single rule against a file."""
        temp_rules = [{'name': 'test_rule', 'content': rule_content}]
        return self.match_file(file_path, temp_rules)

    @staticmethod
    def _fallback_validate(rule_content: str) -> Dict[str, Any]:
        """Basic regex validation when yara-python is not available."""
        errors = []
        if not re.search(r'rule\s+\w+', rule_content):
            errors.append('Missing rule declaration (expected: rule RuleName { ... })')
        if rule_content.count('{') != rule_content.count('}'):
            errors.append('Mismatched braces')
        if 'condition:' not in rule_content:
            errors.append('Missing condition section')
        return {'valid': len(errors) == 0, 'errors': errors, 'fallback': True}

    @staticmethod
    def _fallback_match(file_path: str, rules_list: List[Dict[str, str]]) -> List[Dict[str, Any]]:
        """Basic string matching fallback when yara-python is unavailable."""
        results = []
        try:
            with open(file_path, 'rb') as f:
                content = f.read()
            for rule in rules_list:
                # Very basic extraction of double-quoted strings in strings section
                # This is a fallback and not a full parser
                string_matches = re.findall(
                    r'strings:\s*(.*?)(?:condition:|$)',
                    rule.get('content', ''), re.DOTALL
                )
                if string_matches:
                    for match_block in string_matches:
                        # Find $var = "string" patterns
                        patterns = re.findall(r'\$\w+\s*=\s*"([^"]+)"', match_block)
                        for pattern in patterns:
                            if pattern.encode() in content:
                                results.append({
                                    'rule_name': rule.get('name', 'unknown'),
                                    'namespace': 'fallback',
                                    'tags': [],
                                    'matched_strings': [{'identifier': pattern, 'data': pattern.encode().hex()}],
                                })
        except Exception:
            pass
        return results
