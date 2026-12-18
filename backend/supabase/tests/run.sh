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

echo "Rolling the last four migrations back and applying them again"
for name in 0006_database_advice 0005_google_second_step 0004_scan_results 0003_security_hardening; do
    sql --single-transaction -f "$root/rollbacks/${name}_rollback.sql"
done
sql -c "INSERT INTO auth.users (id, email) VALUES
    ('eeeeeeee-0000-4000-8000-000000000005', 'eve@example.test'), ('ffffffff-0000-4000-8000-000000000006', 'finn@example.test')"
sql -c "UPDATE public.profiles SET mfa_enabled = TRUE WHERE id = 'eeeeeeee-0000-4000-8000-000000000005'"
sql -c "INSERT INTO public.security_preferences (user_id) VALUES ('ffffffff-0000-4000-8000-000000000006')"
for name in 0003_security_hardening 0004_scan_results 0005_google_second_step 0006_database_advice; do
    sql --single-transaction -f "$root/migrations/$name.sql"
done
echo "Checking that people with a second step are still asked for the code after Google"
kept="SELECT string_agg(concat_ws(',', user_id, google_second_step, session_timeout_minutes), ' ' ORDER BY user_id)
    FROM public.security_preferences WHERE user_id::text ~ '^(e|f)'"
if [ "$(value "$kept")" != 'eeeeeeee-0000-4000-8000-000000000005,t,30 ffffffff-0000-4000-8000-000000000006,f,15' ]; then
    echo "FAILED: the choice about Google is wrong: $(value "$kept")" >&2
    exit 1
fi
sql -c "UPDATE public.security_preferences SET google_second_step = FALSE"
sql --single-transaction -f "$root/migrations/0005_google_second_step.sql"
if [ "$(value "SELECT count(*) FROM public.security_preferences WHERE google_second_step")" != 0 ]; then
    echo "FAILED: running the migration again changed what people chose" >&2
    exit 1
fi
sql -c "DELETE FROM auth.users WHERE id::text ~ '^(e|f)'"

echo "Checking again who can see and change what"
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
