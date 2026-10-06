#!/bin/sh
# Applies every migration to an empty PostgreSQL and checks who can see what.
# Needs psql and an empty test server, given by the usual PG* variables:
#
#   docker run -d --name tf-db -e POSTGRES_PASSWORD=test postgres:17-alpine
#   docker cp backend/supabase tf-db:/supabase
#   docker exec -e PGUSER=postgres tf-db sh /supabase/tests/run.sh
#
# Never point this at a real project. It stops if the server is not empty.
set -eu

root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
sql() { psql -X -q -v ON_ERROR_STOP=1 -o /dev/null "$@"; }
value() { psql -X -A -t -v ON_ERROR_STOP=1 -c "$1"; }

export PGOPTIONS='-c client_min_messages=warning'

if [ "$(value "SELECT count(*) FROM pg_namespace WHERE nspname = 'auth'")" != 0 ]; then
    echo "This server already has an auth schema, so it is not an empty test server." >&2
    exit 1
fi

echo "Applying every migration to an empty database"
sql -f "$root/tests/supabase_stub.sql"
for migration in "$root"/migrations/*.sql; do
    echo "  $(basename "$migration")"
    sql --single-transaction -f "$migration"
done

echo "Checking who can see and change what"
sql -f "$root/tests/access_rules.sql"

echo "Rolling the last two migrations back and applying them again"
for name in 0004_scan_results 0003_security_hardening; do
    sql --single-transaction -f "$root/rollbacks/${name}_rollback.sql"
done
for name in 0003_security_hardening 0004_scan_results; do
    sql --single-transaction -f "$root/migrations/$name.sql"
done
sql -f "$root/tests/access_rules.sql"

echo "Checking that results kept in the options move to their columns"
sql -c "INSERT INTO auth.users (id, email) VALUES ('dddddddd-0000-4000-8000-000000000004', 'dana@example.test')"
sql -c "INSERT INTO public.scans (user_id, options) VALUES ('dddddddd-0000-4000-8000-000000000004',
    '{\"enable_ml\": true, \"result\": {\"score\": 46, \"verdict\": \"suspicious\"}, \"review\": {\"at\": \"2026-12-01T10:00:00Z\", \"note\": \"Known\"}}')"
sql -c "INSERT INTO public.findings (scan_id, finding_type, severity, title, details)
    SELECT id, 'entropy', 'low', 'Example', '{\"strings\": {}}' FROM public.scans"
sql --single-transaction -f "$root/migrations/0004_scan_results.sql"
if [ "$(value "SELECT finding_type FROM public.findings")" != strings ]; then
    echo "FAILED: a finding about text kept its old type" >&2
    exit 1
fi
moved=$(value "SELECT concat_ws(',', score, verdict, analysis ->> 'score', review_note, reviewed_at IS NOT NULL, options) FROM public.scans")
if [ "$moved" != '46,suspicious,46,Known,t,{"enable_ml": true}' ]; then
    echo "FAILED: a stored result did not move to its columns: $moved" >&2
    exit 1
fi
sql -c "DELETE FROM auth.users WHERE id = 'dddddddd-0000-4000-8000-000000000004'"

echo "Checking that the first migration never deletes data"
sql -c "INSERT INTO auth.users (id, email) VALUES ('cccccccc-0000-4000-8000-000000000003', 'cleo@example.test')"
sql -c "INSERT INTO public.scans (user_id) VALUES ('cccccccc-0000-4000-8000-000000000003')"
if sql -f "$root/migrations/0000_initial_schema.sql" 2>/dev/null; then
    echo "FAILED: the first migration ran again on a database that holds data" >&2
    exit 1
fi
# Even a client that carries on after errors must leave the rows alone.
psql -X -q -v ON_ERROR_STOP=0 -o /dev/null -f "$root/migrations/0000_initial_schema.sql" 2>/dev/null || true
if [ "$(value 'SELECT count(*) FROM public.scans')" != 1 ]; then
    echo "FAILED: the first migration deleted existing scans" >&2
    exit 1
fi

echo "Database checks passed"
