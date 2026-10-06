"""A small stand-in for the Supabase client that keeps its rows in memory."""
import copy
import re
from types import SimpleNamespace

from postgrest.exceptions import APIError

CHILD_KEYS = {'scan_files': 'scan_id', 'findings': 'scan_id', 'rule_matches': 'finding_id'}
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

    def update(self, changes):
        return self._do('update', changes)

    def delete(self):
        return self._do('delete')

    def _where(self, test):
        self.filters.append(test)
        return self

    def eq(self, key, value):
        return self._where(lambda row: row.get(key) == value)

    def in_(self, key, values):
        return self._where(lambda row: row.get(key) in values)

    def lt(self, key, value):
        return self._where(lambda row: row.get(key) < value)

    def gt(self, key, value):
        return self._where(lambda row: row.get(key) > value)

    def gte(self, key, value):
        return self._where(lambda row: row.get(key) >= value)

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
        if self.action == 'insert':
            added = self.payload if isinstance(self.payload, list) else [self.payload]
            rows.extend(copy.deepcopy(added))
            return SimpleNamespace(data=added, count=None)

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
            if child not in CHILD_KEYS:
                continue
            row[child] = [
                copy.deepcopy(item) for item in self.database.rows(child)
                if item.get(CHILD_KEYS[child]) == row['id']
            ]
        return row
