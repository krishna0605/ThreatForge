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
TRY_TIMEOUT_SECONDS = 10
MOST_SHOWN_BYTES = 50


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

    def validate_rule(self, content: str) -> Dict[str, Any]:
        """Whether a rule can be used, the rules it names, and what is wrong with it on which line."""
        try:
            compiled = yara.compile(source=content, includes=False)
        except yara.Error as error:
            return {'valid': False, 'errors': [_with_line(str(error), content)], 'warnings': [], 'names': []}
        names = [rule.identifier for rule in compiled]
        if not names:
            return {'valid': False, 'errors': [{'line': None, 'message': 'There is no rule in this text.'}],
                    'warnings': [], 'names': []}
        return {'valid': True, 'errors': [], 'warnings': [_with_line(text, content) for text in compiled.warnings],
                'names': names}

    def try_rule(self, content: str, data: bytes) -> List[Dict[str, Any]]:
        """The rules in `content` that find something in `data`, and where."""
        compiled = yara.compile(source=content, includes=False)
        return [{
            'rule_name': match.rule,
            'places': [
                {'offset': instance.offset, 'identifier': string.identifier,
                 'data': instance.matched_data[:MOST_SHOWN_BYTES].hex()}
                for string, instance in islice(
                    ((string, instance) for string in match.strings for instance in string.instances),
                    MAX_PLACES_PER_RULE)
            ],
        } for match in compiled.match(data=data, timeout=TRY_TIMEOUT_SECONDS)]


@lru_cache(maxsize=8)
def _compiled(contents: tuple[str, ...]):
    """The rules ready to use, and the numbers of those that cannot be read.

    Preparing the rules takes longer than using them, so the last sets are kept. One broken rule
    must not switch the others off: when the whole set cannot be prepared, each is tried alone.
    """
    sources = {str(number): content for number, content in enumerate(contents)}
    if not sources:
        return None, ()
    try:
        return _compile(sources), ()
    except yara.Error:
        pass
    readable, broken = {}, []
    for number, content in sources.items():
        try:
            _compile({number: content})
            readable[number] = content
        except yara.Error:
            broken.append(int(number))
    return _compile(readable) if readable else None, tuple(broken)


def _compile(sources: Dict[str, str]):
    # Rules are written by users, so they may not read other files on the server.
    return yara.compile(sources=sources, includes=False)


def _with_line(text: str, content: str) -> Dict[str, Any]:
    """Split 'line 8: undefined string "$b"' into the line and the message."""
    found = re.match(r'(?:.*?)\(?line (\d+)\)?: (?:error: |warning: )?(.*)', text, re.DOTALL)
    if not found:
        return {'line': None, 'message': text}
    line, message = int(found[1]), found[2]
    named = re.search(r'"([^"]+)"', message)
    if named:
        # YARA notices some mistakes one word too late, which can be on a later line.
        above = content.splitlines()[:line]
        line = next((number for number in range(len(above), 0, -1) if named[1] in above[number - 1]), line)
    return {'line': line, 'message': message[:1].upper() + message[1:]}
