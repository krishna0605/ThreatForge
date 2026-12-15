-- Rollback for migrations/0006_database_advice.sql.
-- Kept outside migrations/ so tooling never applies it automatically.
-- Run in the Supabase SQL editor only if 0006 breaks something. It lets signed-in
-- people read their own rows from the browser again, as after 0004.

GRANT SELECT ON ALL TABLES IN SCHEMA public TO authenticated;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public GRANT SELECT ON TABLES TO authenticated;
REVOKE SELECT ON public.profiles FROM authenticated;
GRANT SELECT (id, email, display_name, avatar_url, mfa_enabled, role, created_at, updated_at)
    ON public.profiles TO authenticated;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_publication_tables
        WHERE pubname = 'supabase_realtime' AND schemaname = 'public' AND tablename = 'scans'
    ) THEN
        ALTER PUBLICATION supabase_realtime ADD TABLE public.scans;
    END IF;
END $$;

-- The rewritten rules and the new indexes stay, because they give the same answers.
-- The dropped indexes are in 0002_research_artifacts.sql, should one be missed.
