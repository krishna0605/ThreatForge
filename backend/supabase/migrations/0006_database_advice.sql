-- What Supabase's security and performance advisors asked for.
-- Safe to re-run, and safe to apply while the app is in use: the backend uses the
-- service key, which none of this limits. Undo with rollbacks/0006_database_advice_rollback.sql.

-- 1. The browser only signs people in with Supabase. Scans, reports and everything
--    else come from the backend, so browsers lose access to the tables altogether.
--    Column grants, like the ones on profiles, are taken back by the same command.
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM authenticated;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public REVOKE ALL ON TABLES FROM authenticated;

-- Nothing listens for changes to scans any more. The app asks the backend instead.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_publication_tables
        WHERE pubname = 'supabase_realtime' AND schemaname = 'public' AND tablename = 'scans'
    ) THEN
        ALTER PUBLICATION supabase_realtime DROP TABLE public.scans;
    END IF;
END $$;

-- 2. Row level security stays as the second lock behind that. Every rule looked up
--    the signed-in person again for each row. Inside a SELECT it happens once per query.
DO $$
DECLARE
    rule RECORD;
    once CONSTANT TEXT := '(SELECT auth.uid())';
    each_row CONSTANT TEXT := '(?<!SELECT )auth\.uid\(\)';
BEGIN
    FOR rule IN SELECT * FROM pg_policies
                WHERE schemaname = 'public' AND concat(qual, ' ', with_check) ~ each_row LOOP
        EXECUTE format('ALTER POLICY %I ON public.%I', rule.policyname, rule.tablename)
            || coalesce(' USING (' || regexp_replace(rule.qual, each_row, once, 'g') || ')', '')
            || coalesce(' WITH CHECK (' || regexp_replace(rule.with_check, each_row, once, 'g') || ')', '');
    END LOOP;
END $$;

-- The rule for all commands on this table already covers reading.
DROP POLICY IF EXISTS "Users can view own preferences" ON public.security_preferences;

-- Share links had no rule at all, which also means no access. Now it says so.
DROP POLICY IF EXISTS "Only the backend uses share links" ON public.shared_reports;
CREATE POLICY "Only the backend uses share links" ON public.shared_reports
    TO anon, authenticated USING (FALSE);

-- 3. Columns that point to another table. Without an index, deleting a person or a
--    scan reads each of these tables from start to end.
CREATE INDEX IF NOT EXISTS idx_api_keys_user_id ON public.api_keys(user_id);
CREATE INDEX IF NOT EXISTS idx_findings_scan_file_id ON public.findings(scan_file_id);
CREATE INDEX IF NOT EXISTS idx_ip_whitelist_user_id ON public.ip_whitelist(user_id);
CREATE INDEX IF NOT EXISTS idx_model_outputs_model_version_id ON public.model_outputs(model_version_id);
CREATE INDEX IF NOT EXISTS idx_model_outputs_scan_id ON public.model_outputs(scan_id);
CREATE INDEX IF NOT EXISTS idx_research_experiments_user_id ON public.research_experiments(user_id);
CREATE INDEX IF NOT EXISTS idx_rule_matches_rule_id ON public.rule_matches(rule_id);
CREATE INDEX IF NOT EXISTS idx_shared_reports_scan_id ON public.shared_reports(scan_id);
CREATE INDEX IF NOT EXISTS idx_shared_reports_user_id ON public.shared_reports(user_id);
CREATE INDEX IF NOT EXISTS idx_user_sessions_user_id ON public.user_sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_yara_rules_user_id ON public.yara_rules(user_id);

-- 4. Indexes no query needs. They only slow down writing. The first one repeats the
--    index behind the unique run_id. The tables of the others hold a few dozen rows,
--    or the unique index on experiment and model already answers the question.
DROP INDEX IF EXISTS public.idx_research_experiments_run_id;
DROP INDEX IF EXISTS public.idx_research_experiments_dataset_task;
DROP INDEX IF EXISTS public.idx_research_experiments_experiment_id;
DROP INDEX IF EXISTS public.idx_research_experiments_created_at;
DROP INDEX IF EXISTS public.idx_research_experiments_metrics_summary;
DROP INDEX IF EXISTS public.idx_model_versions_dataset_task_model;
DROP INDEX IF EXISTS public.idx_model_versions_model_stage;
DROP INDEX IF EXISTS public.idx_model_versions_is_active;
DROP INDEX IF EXISTS public.idx_model_outputs_dataset_task_model;
