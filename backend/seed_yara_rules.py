"""
Puts the rules from yara_rules/ into Supabase, and updates the ones that changed.
Safe to run again. Whether a rule is switched on stays as it is.
Run: python seed_yara_rules.py
"""
import os
import re
import uuid
from pathlib import Path

YARA_DIR = Path(__file__).parent / 'yara_rules'
SEVERITIES = ('low', 'medium', 'high', 'critical')


def read_rules() -> list[dict]:
    """One entry per file. Its severity is the highest one among the rules in the file."""
    entries = []
    for file in sorted(YARA_DIR.rglob('*.yar')):
        content = file.read_text(encoding='utf-8')
        named = re.findall(r'severity\s*=\s*"(\w+)"', content)
        entries.append({
            'name': file.stem,
            'rule_content': content,
            'category': file.parent.name,
            'severity': max((level for level in named if level in SEVERITIES), key=SEVERITIES.index, default='medium'),
        })
    return entries


def seed(supabase) -> dict:
    """Returns how many entries were added, updated and already up to date."""
    count = {'added': 0, 'updated': 0, 'unchanged': 0}
    stored = supabase.table('yara_rules').select('id, name, rule_content, category, severity') \
        .eq('is_builtin', True).execute().data or []
    by_name = {row['name']: row for row in stored}
    for entry in read_rules():
        row = by_name.get(entry['name'])
        if not row:
            supabase.table('yara_rules').insert({
                'id': str(uuid.uuid4()), **entry, 'is_enabled': True, 'is_builtin': True,
            }).execute()
            count['added'] += 1
        elif any(row.get(key) != value for key, value in entry.items()):
            supabase.table('yara_rules').update(entry).eq('id', row['id']).execute()
            count['updated'] += 1
        else:
            count['unchanged'] += 1
    return count


if __name__ == '__main__':
    from dotenv import load_dotenv
    from supabase import create_client

    load_dotenv()
    print(seed(create_client(os.environ['SUPABASE_URL'], os.environ['SUPABASE_SERVICE_KEY'])))
