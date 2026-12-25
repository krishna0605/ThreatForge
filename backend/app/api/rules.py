"""Detection rules: the built-in ones, and those a person writes."""
import logging
import re
from datetime import datetime, timezone

import yara
from flask import jsonify, request
from flask_jwt_extended import jwt_required

from . import api_bp
from ..extensions import limiter
from ..schemas.rules import MOST_CHARACTERS, CreateRuleSchema, RuleTextSchema, UpdateRuleSchema
from ..services import activity, ordinary_files
from ..services.off_the_loop import off_the_loop
from ..services.yara_engine import YaraEngine
from ..supabase_client import supabase
from ..utils.auth import get_current_user_id
from ..utils.validation import validate_json

logger = logging.getLogger('threatforge.rules')

yara_engine = YaraEngine()

MOST_RULES = 100
LARGEST_TEST_FILE = 10 * 1024 * 1024
LIST_FIELDS = ('id', 'name', 'category', 'severity', 'is_enabled', 'is_builtin', 'created_at', 'updated_at')


def _summary(row: dict) -> dict:
    """What the list shows. The description comes from the rule itself."""
    content = row.get('rule_content') or ''
    described = re.search(r'description\s*=\s*"((?:[^"\\]|\\.)*)"', content)
    return {
        **{name: row.get(name) for name in LIST_FIELDS},
        'description': described[1] if described else None,
        'rule_count': len(re.findall(r'^\s*(?:private\s+|global\s+)*rule\s+\w+', content, re.MULTILINE)),
    }


def _load(rule_id) -> dict | None:
    """One rule this person may read."""
    rows = supabase.table('yara_rules').select('*').eq('id', str(rule_id)).limit(1).execute().data
    if rows and (rows[0].get('is_builtin') or rows[0].get('user_id') == get_current_user_id()):
        return rows[0]
    return None


def _load_own(rule_id):
    """One rule this person may change, or the answer that says why not."""
    rule = _load(rule_id)
    if not rule:
        return None, (jsonify({'error': 'This rule does not exist.'}), 404)
    if rule.get('is_builtin'):
        return None, (jsonify({'error': 'Built-in rules cannot be changed. Copy the rule to make your own.'}), 403)
    return rule, None


def _refusal(content: str):
    """The answer for a rule that cannot be used, or None when it is fine."""
    checked = yara_engine.validate_rule(content)
    if checked['valid']:
        return None
    first = checked['errors'][0]
    where = f"Line {first['line']}: " if first['line'] else ''
    return jsonify({'error': f"{where}{first['message']}", 'errors': checked['errors']}), 400


@api_bp.route('/rules', methods=['GET'])
@jwt_required()
def list_rules():
    """The person's own rules, newest first, and then the built-in ones."""
    user_id = get_current_user_id()
    rows = supabase.table('yara_rules').select('*') \
        .or_(f'user_id.eq.{user_id},is_builtin.eq.true').order('created_at', desc=True).execute().data or []
    rows.sort(key=lambda row: bool(row.get('is_builtin')))
    return jsonify({'rules': [_summary(row) for row in rows], 'total': len(rows)}), 200


@api_bp.route('/rules/<uuid:rule_id>', methods=['GET'])
@jwt_required()
def get_rule(rule_id):
    rule = _load(rule_id)
    if not rule:
        return jsonify({'error': 'This rule does not exist.'}), 404
    return jsonify({'rule': {**_summary(rule), 'rule_content': rule['rule_content']}}), 200


@api_bp.route('/rules', methods=['POST'])
@jwt_required()
@validate_json(CreateRuleSchema)
def create_rule():
    user_id = get_current_user_id()
    wanted = request.validated_data
    refused = _refusal(wanted.rule_content)
    if refused:
        return refused
    own = supabase.table('yara_rules').select('id').eq('user_id', user_id).execute().data or []
    if len(own) >= MOST_RULES:
        return jsonify({'error': f'You can keep {MOST_RULES} rules. Delete one you no longer use.'}), 400

    rule = supabase.table('yara_rules').insert({
        **wanted.model_dump(), 'user_id': user_id, 'is_enabled': True, 'is_builtin': False,
    }).execute().data[0]
    activity.record(user_id, 'rule_created', 'yara_rule', rule.get('id'), {'name': wanted.name})
    return jsonify({'rule': {**_summary(rule), 'rule_content': rule['rule_content']}}), 201


@api_bp.route('/rules/<uuid:rule_id>', methods=['PUT'])
@jwt_required()
@validate_json(UpdateRuleSchema)
def update_rule(rule_id):
    rule, refused = _load_own(rule_id)
    if refused:
        return refused
    changes = request.validated_data.model_dump(exclude_none=True)
    if 'rule_content' in changes:
        refused = _refusal(changes['rule_content'])
        if refused:
            return refused
    changes['updated_at'] = datetime.now(timezone.utc).isoformat()
    supabase.table('yara_rules').update(changes).eq('id', str(rule_id)).execute()
    rule = {**rule, **changes}
    return jsonify({'rule': {**_summary(rule), 'rule_content': rule['rule_content']}}), 200


@api_bp.route('/rules/<uuid:rule_id>', methods=['DELETE'])
@jwt_required()
def delete_rule(rule_id):
    rule, refused = _load_own(rule_id)
    if refused:
        return refused
    supabase.table('yara_rules').delete().eq('id', str(rule_id)).execute()
    activity.record(get_current_user_id(), 'rule_deleted', 'yara_rule', str(rule_id), {'name': rule['name']})
    return jsonify({'message': 'Rule deleted'}), 200


@api_bp.route('/rules/validate', methods=['POST'])
@jwt_required()
@validate_json(RuleTextSchema)
def validate_rule():
    """Check a rule without saving it."""
    content = request.validated_data.rule_content
    answer = yara_engine.validate_rule(content)
    ordinary = off_the_loop(lambda: ordinary_files.warning(content)) if answer['valid'] else None
    if ordinary:
        answer['warnings'].append(ordinary)
    return jsonify(answer), 200


@api_bp.route('/rules/test', methods=['POST'])
@jwt_required()
@limiter.limit('30/minute')
def test_rule():
    """Try a rule on a file or on some text, without saving either."""
    content = request.form.get('rule_content', '')
    if not content.strip() or len(content) > MOST_CHARACTERS:
        return jsonify({'error': 'Write a rule first.'}), 400
    sample = request.files.get('file')
    data = sample.read(LARGEST_TEST_FILE + 1) if sample else request.form.get('text', '').encode()
    if not data:
        return jsonify({'error': 'Choose a file or enter some text to try the rule on.'}), 400
    if len(data) > LARGEST_TEST_FILE:
        return jsonify({'error': 'Rules can be tried on files of up to 10 MB.'}), 400

    refused = _refusal(content)
    if refused:
        return refused
    try:
        return jsonify({'matches': yara_engine.try_rule(content, data)}), 200
    except yara.TimeoutError:
        return jsonify({'error': 'The rule took too long. Simplify its patterns and try again.'}), 400
