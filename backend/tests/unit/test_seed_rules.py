"""The built-in rules reach the database once, and follow when their files change."""
from seed_yara_rules import read_rules, seed
from tests.fake_supabase import FakeSupabase


def test_seeding_adds_then_updates_then_rests():
    database, total = FakeSupabase(), len(read_rules())
    assert seed(database) == {'added': total, 'updated': 0, 'unchanged': 0}

    row = database.rows('yara_rules')[0]
    row.update(rule_content='rule old { condition: false }', is_enabled=False)
    own = {'id': 'mine', 'name': row['name'], 'rule_content': 'mine', 'is_builtin': False}
    database.rows('yara_rules').append(own)

    assert seed(database) == {'added': 0, 'updated': 1, 'unchanged': total - 1}
    assert row['rule_content'] != 'rule old { condition: false }'
    assert row['is_enabled'] is False and own['rule_content'] == 'mine'
    assert seed(database) == {'added': 0, 'updated': 0, 'unchanged': total}
