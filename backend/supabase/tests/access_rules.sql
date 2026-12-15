-- Proves who can see and change what: browsers reach no table at all, and should
-- they ever get access again, people see only their own rows. Everything here is
-- rolled back at the end.
BEGIN;

CREATE SCHEMA checks;
GRANT USAGE ON SCHEMA checks TO anon, authenticated, service_role;

CREATE FUNCTION checks.expect(label TEXT, actual BIGINT, expected BIGINT) RETURNS VOID LANGUAGE plpgsql AS $$
BEGIN
    IF actual IS DISTINCT FROM expected THEN
        RAISE EXCEPTION 'FAILED: % (expected %, got %)', label, expected, actual;
    END IF;
END $$;

-- Runs a statement that must be refused. A statement that simply matches no
-- rows is not a refusal, so use checks.changes() for those.
CREATE FUNCTION checks.refused(label TEXT, statement TEXT) RETURNS VOID LANGUAGE plpgsql AS $$
BEGIN
    BEGIN
        EXECUTE statement;
    EXCEPTION WHEN insufficient_privilege THEN
        RETURN;
    END;
    RAISE EXCEPTION 'FAILED: % was allowed', label;
END $$;

CREATE FUNCTION checks.changes(statement TEXT) RETURNS BIGINT LANGUAGE plpgsql AS $$
DECLARE
    changed BIGINT;
BEGIN
    EXECUTE statement;
    GET DIAGNOSTICS changed = ROW_COUNT;
    RETURN changed;
END $$;

-- ---------------------------------------------------------------------------
-- Two people with one row each in every table.
-- ---------------------------------------------------------------------------
INSERT INTO auth.users (id, email, raw_user_meta_data) VALUES
    ('aaaaaaaa-0000-4000-8000-000000000001', 'asha@example.test', '{"display_name": "Asha"}'),
    ('bbbbbbbb-0000-4000-8000-000000000002', 'ben@example.test', '{}');

SELECT checks.expect('sign-up creates a profile', (SELECT count(*) FROM public.profiles), 2);
SELECT checks.expect('sign-up keeps the chosen name, or uses the email name',
    (SELECT count(*) FROM public.profiles WHERE display_name IN ('Asha', 'ben')), 2);

CREATE TEMP TABLE people AS SELECT id AS user_id, gen_random_uuid() AS scan_id, gen_random_uuid() AS finding_id
    FROM public.profiles;

INSERT INTO public.scans (id, user_id) SELECT scan_id, user_id FROM people;
INSERT INTO public.scan_files (scan_id, filename) SELECT scan_id, 'sample.bin' FROM people;
INSERT INTO public.findings (id, scan_id, finding_type, severity, title)
    SELECT finding_id, scan_id, 'malware', 'high', 'Example' FROM people;
INSERT INTO public.rule_matches (finding_id, rule_name) SELECT finding_id, 'example' FROM people;
INSERT INTO public.shared_reports (scan_id, user_id, share_token, expires_at)
    SELECT scan_id, user_id, user_id::text, now() + INTERVAL '7 days' FROM people;
INSERT INTO public.yara_rules (user_id, name, rule_content) SELECT user_id, 'mine', 'rule mine {}' FROM people;
INSERT INTO public.yara_rules (name, rule_content, is_builtin) VALUES ('built in', 'rule builtin {}', TRUE);
INSERT INTO public.api_keys (user_id, key_hash, key_prefix) SELECT user_id, user_id::text, 'tf_' FROM people;
INSERT INTO public.activity_logs (user_id, action) SELECT user_id, 'login' FROM people;
INSERT INTO public.audit_logs (user_id, action) SELECT user_id, 'login' FROM people;
INSERT INTO public.user_sessions (user_id, token_jti) SELECT user_id, user_id::text FROM people;
INSERT INTO public.security_preferences (user_id) SELECT user_id FROM people;
INSERT INTO public.ip_whitelist (user_id, cidr_range) SELECT user_id, '10.0.0.0/8' FROM people;
INSERT INTO public.notification_preferences (user_id) SELECT user_id FROM people;
INSERT INTO public.notifications (user_id, type, title) SELECT user_id, 'scan', 'Example' FROM people;
INSERT INTO public.research_experiments (user_id, experiment_id, run_id, task, dataset_id)
    SELECT user_id, 'example', user_id::text, 'malware', 'example' FROM people;
INSERT INTO public.model_versions (experiment_id, model_name, model_version, task, dataset_id)
    SELECT id, 'example', '1', 'malware', 'example' FROM public.research_experiments;
INSERT INTO public.model_outputs (experiment_id, sample_id, task, dataset_id, model_name)
    SELECT id, 'example', 'malware', 'example', 'example' FROM public.research_experiments;

-- ---------------------------------------------------------------------------
-- Every table, including ones added later.
-- ---------------------------------------------------------------------------
DO $$
DECLARE
    t RECORD;
    row_total BIGINT;
BEGIN
    FOR t IN SELECT c.oid, c.relname, c.relrowsecurity FROM pg_class c
             WHERE c.relnamespace = 'public'::regnamespace AND c.relkind IN ('r', 'p') LOOP
        IF NOT t.relrowsecurity THEN
            RAISE EXCEPTION 'FAILED: row level security is off on public.%', t.relname;
        END IF;
        IF has_table_privilege('anon', t.oid, 'SELECT, INSERT, UPDATE, DELETE, TRUNCATE') THEN
            RAISE EXCEPTION 'FAILED: visitors have access to public.%', t.relname;
        END IF;
        IF has_table_privilege('authenticated', t.oid, 'SELECT, INSERT, UPDATE, DELETE, TRUNCATE')
            OR has_any_column_privilege('authenticated', t.oid, 'SELECT, INSERT, UPDATE') THEN
            RAISE EXCEPTION 'FAILED: signed-in people have direct access to public.%', t.relname;
        END IF;
        EXECUTE format('SELECT count(*) FROM public.%I', t.relname) INTO row_total;
        IF row_total = 0 THEN
            RAISE EXCEPTION 'FAILED: this test has no rows for public.%. Add some above.', t.relname;
        END IF;
    END LOOP;
END $$;

CREATE TABLE public.added_later (id INT);
SELECT checks.expect('visitors get no access to tables added later',
    has_table_privilege('anon', 'public.added_later', 'SELECT')::int, 0);
SELECT checks.expect('signed-in people cannot change tables added later',
    has_table_privilege('authenticated', 'public.added_later', 'INSERT, UPDATE, DELETE, TRUNCATE')::int, 0);
DROP TABLE public.added_later;

-- ---------------------------------------------------------------------------
-- Visitors
-- ---------------------------------------------------------------------------
SET LOCAL ROLE anon;
SELECT checks.refused('a visitor reading scans', 'SELECT * FROM public.scans');
SELECT checks.refused('a visitor reading share links', 'SELECT * FROM public.shared_reports');
SELECT checks.refused('a visitor creating a scan',
    $q$INSERT INTO public.scans (user_id) VALUES ('aaaaaaaa-0000-4000-8000-000000000001')$q$);

-- ---------------------------------------------------------------------------
-- Asha, signed in
-- ---------------------------------------------------------------------------
SET LOCAL ROLE authenticated;
SET LOCAL request.jwt.claims = '{"sub": "aaaaaaaa-0000-4000-8000-000000000001"}';
SELECT checks.refused('reading the own scans past the backend', 'SELECT * FROM public.scans');
SELECT checks.refused('reading the own profile past the backend', 'SELECT email FROM public.profiles');
SELECT checks.refused('giving a scan another verdict', $q$UPDATE public.scans SET verdict = 'clean'$q$);
SELECT checks.refused('taking another role', $q$UPDATE public.profiles SET role = 'admin'$q$);
SELECT checks.refused('adding a finding',
    $q$INSERT INTO public.findings (scan_id, finding_type, severity, title)
       VALUES (gen_random_uuid(), 'malware', 'low', 'Example')$q$);

-- The second lock: with access to the tables, the rules still show only the own rows.
RESET ROLE;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO authenticated;
SET LOCAL ROLE authenticated;

DO $$
DECLARE
    me CONSTANT UUID := auth.uid();
    t TEXT;
    visible BIGINT;
    mine BIGINT;
BEGIN
    FOREACH t IN ARRAY ARRAY['scans', 'api_keys', 'activity_logs', 'audit_logs', 'user_sessions',
                             'security_preferences', 'ip_whitelist', 'notification_preferences',
                             'notifications', 'research_experiments'] LOOP
        EXECUTE format('SELECT count(*), count(*) FILTER (WHERE user_id = $1) FROM public.%I', t)
            INTO visible, mine USING me;
        PERFORM checks.expect(t || ': own rows are visible', mine, 1);
        PERFORM checks.expect(t || ': nothing else is visible', visible, 1);
    END LOOP;
END $$;

SELECT checks.expect('profiles: only the own one', (SELECT count(*) FROM public.profiles), 1);
SELECT checks.expect('profiles: it is the own one', (SELECT count(*) FROM public.profiles WHERE id = auth.uid()), 1);
SELECT checks.expect('scan files: only from own scans', (SELECT count(*) FROM public.scan_files), 1);
SELECT checks.expect('findings: only from own scans', (SELECT count(*) FROM public.findings), 1);
SELECT checks.expect('rule matches: only from own scans', (SELECT count(*) FROM public.rule_matches), 1);
SELECT checks.expect('rules: own and built-in', (SELECT count(*) FROM public.yara_rules), 2);
SELECT checks.expect('model versions: only own', (SELECT count(*) FROM public.model_versions), 1);
SELECT checks.expect('model outputs: only own', (SELECT count(*) FROM public.model_outputs), 1);
SELECT checks.expect('share links: only through the backend', (SELECT count(*) FROM public.shared_reports), 0);

-- Even the own rows only change through the backend.
SELECT checks.refused('giving a scan another verdict', $q$UPDATE public.scans SET verdict = 'clean'$q$);
SELECT checks.refused('taking another role', $q$UPDATE public.profiles SET role = 'admin'$q$);
SELECT checks.refused('adding a finding',
    $q$INSERT INTO public.findings (scan_id, finding_type, severity, title)
       SELECT id, 'malware', 'low', 'Example' FROM public.scans$q$);
SELECT checks.refused('reading the secret behind the sign-in codes', 'SELECT mfa_secret FROM public.profiles');
SELECT checks.refused('reading recovery codes', 'SELECT recovery_codes FROM public.profiles');
SELECT checks.refused('reading a password hash', 'SELECT password_hash FROM public.profiles');

-- ---------------------------------------------------------------------------
-- The backend
-- ---------------------------------------------------------------------------
RESET ROLE;
SELECT checks.expect('Ben still has a scan',
    (SELECT count(*) FROM public.scans WHERE user_id = 'bbbbbbbb-0000-4000-8000-000000000002'), 1);
SET LOCAL ROLE service_role;
SELECT checks.expect('the backend stores results', checks.changes(
    $q$UPDATE public.scans SET score = 85, verdict = 'malicious', analysis = '{"checks": []}'$q$), 2);
SELECT checks.expect('the backend changes names', checks.changes(
    $q$UPDATE public.profiles SET display_name = 'changed'$q$), 2);
SELECT checks.expect('the backend sees every scan', (SELECT count(*) FROM public.scans), 2);
SELECT checks.expect('the backend sees every share link', (SELECT count(*) FROM public.shared_reports), 2);
RESET ROLE;

SELECT checks.expect('live scan updates are published', (
    SELECT count(*) FROM pg_publication_tables
    WHERE pubname = 'supabase_realtime' AND schemaname = 'public' AND tablename = 'scans'), 1);

ROLLBACK;
