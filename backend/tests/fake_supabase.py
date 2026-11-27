"""A small stand-in for the Supabase client that keeps its rows in memory."""
import copy
import re
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

from postgrest.exceptions import APIError

CHILD_KEYS = {'scan_files': 'scan_id', 'findings': 'scan_id', 'rule_matches': 'finding_id'}
PERSON_KEYS = {'security_preferences': 'user_id', 'ip_whitelist': 'user_id'}
PARENT_KEYS = {'findings': 'scan_id', 'scan_files': 'scan_id'}
RESULT_COLUMNS = ('analysis', 'score', 'verdict', 'reviewed_at', 'review_note')
MOST_ROWS = 1000  # what the real service returns at most


def like(pattern, flags=0):
    parts = re.findall(r'\\.|%|_|[^\\%_]+', pattern)
    expression = ''.join(
        '.*' if part == '%' else '.' if part == '_' else re.escape(part.lstrip('\\')) for part in parts)
    return re.compile(expression, flags | re.DOTALL)


def dig(row, path):
    """Read a column, or a value inside a JSON column such as options->result->>verdict."""
    first, *rest = re.split(r'->>?', path)
    value = row.get(first)
    for key in rest:
        value = (value or {}).get(key)
    return value


class FakeSupabase:
    def __init__(self, result_columns=True, **tables):
        self.tables = {name: list(rows) for name, rows in tables.items()}
        self.result_columns = result_columns

    def table(self, name):
        return Query(self, name)

    def rows(self, name):
        return self.tables.setdefault(name, [])


class Query:
    def __init__(self, database, name):
        self.database, self.name = database, name
        self.action, self.payload, self.columns = 'select', None, '*'
        self.filters, self.sorting, self.window, self.negate = [], [], slice(None), False

    def _do(self, action, payload=None):
        self.action, self.payload = action, payload
        self._refuse_unknown(payload if isinstance(payload, dict) else {})
        return self

    def _refuse_unknown(self, names):
        if self.name == 'scans' and not self.database.result_columns:
            for name in RESULT_COLUMNS:
                if name in names:
                    raise APIError({'code': '42703', 'message': f'column scans.{name} does not exist'})

    def select(self, columns='*', count=None):
        self._refuse_unknown(re.sub(r'[\w!]+\([^)]*\)', '', columns).split(','))
        self.columns = columns
        return self

    def insert(self, rows):
        return self._do('insert', rows)

    def upsert(self, row):
        """Rows of these tables are told apart by the person they belong to."""
        return self._do('upsert', row)

    def update(self, changes):
        return self._do('update', changes)

    def delete(self):
        return self._do('delete')

    @property
    def not_(self):
        self.negate = True
        return self

    def _where(self, key, test):
        """Keep rows whose value passes. For a joined table, one matching row is enough."""
        self._refuse_unknown([re.split(r'->|\.', key)[0]])
        wanted, self.negate = not self.negate, False
        self.filters.append(lambda row: any(bool(test(value)) == wanted for value in self._values(row, key)))
        return self

    def _values(self, row, key):
        table, _, column = key.rpartition('.')
        if not table:
            return [dig(row, key)]
        if table in CHILD_KEYS:
            rows = [item for item in self.database.rows(table) if item.get(CHILD_KEYS[table]) == row['id']]
        else:
            rows = [item for item in self.database.rows(table) if item['id'] == row.get(PARENT_KEYS[self.name])]
        return [dig(item, column) for item in rows]

    def eq(self, key, value):
        return self._where(key, lambda found: found == value)

    def in_(self, key, values):
        return self._where(key, lambda found: found in values)

    def lt(self, key, value):
        return self._where(key, lambda found: found < value)

    def gt(self, key, value):
        return self._where(key, lambda found: found > value)

    def gte(self, key, value):
        return self._where(key, lambda found: found >= value)

    def is_(self, key, value):
        assert value == 'null'
        return self._where(key, lambda found: found is None)

    def like(self, key, pattern):
        return self._where(key, lambda found: found is not None and like(pattern).fullmatch(found))

    def ilike(self, key, pattern):
        return self._where(key, lambda found: found is not None and like(pattern, re.IGNORECASE).fullmatch(found))

    def or_(self, _):
        return self

    def order(self, key, desc=False, nullsfirst=None):
        self.sorting.append((key, desc))
        return self

    def limit(self, count):
        self.window = slice(0, count)
        return self

    def range(self, start, end):
        self.window = slice(start, end + 1)
        return self

    def execute(self):
        rows = self.database.rows(self.name)
        if self.action == 'upsert':
            old = next((row for row in rows if row['user_id'] == self.payload['user_id']), None)
            if old:
                old.update(copy.deepcopy(self.payload))
                return SimpleNamespace(data=[old], count=None)
        if self.action in ('insert', 'upsert'):
            added = self.payload if isinstance(self.payload, list) else [self.payload]
            made = {'id': str(uuid.uuid4()), 'created_at': datetime.now(timezone.utc).isoformat()}
            added = [{**made, **copy.deepcopy(row)} for row in added]
            rows.extend(added)
            return SimpleNamespace(data=copy.deepcopy(added), count=None)

        matching = [row for row in rows if all(test(row) for test in self.filters)]
        if self.action == 'update':
            for row in matching:
                row.update(copy.deepcopy(self.payload))
        elif self.action == 'delete':
            self.database.tables[self.name] = [row for row in rows if row not in matching]
        # Sorting by the least important column first keeps its order within the others. No value comes last.
        for key, down in reversed(self.sorting):
            empty = [row for row in matching if dig(row, key) is None]
            matching = sorted((row for row in matching if dig(row, key) is not None),
                              key=lambda row: dig(row, key), reverse=down) + empty

        found = [self._with_children(row) for row in matching[self.window][:MOST_ROWS]]
        return SimpleNamespace(data=found, count=len(matching))

    def _with_children(self, row):
        row = copy.deepcopy(row)
        for name, path in re.findall(r'(\w+):([\w>-]+)', self.columns):
            row[name] = dig(row, path)
        for child in re.findall(r'(\w+)(?:!inner)?\(', self.columns):
            column = {**CHILD_KEYS, **PERSON_KEYS}.get(child)
            if not column:
                continue
            found = [copy.deepcopy(item) for item in self.database.rows(child) if item.get(column) == row['id']]
            # A person has one row of preferences, so the real service does not send a list.
            row[child] = found if child != 'security_preferences' else found[0] if found else None
        return row
