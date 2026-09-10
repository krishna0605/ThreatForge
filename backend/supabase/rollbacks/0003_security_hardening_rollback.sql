-- Rollback for migrations/0003_security_hardening.sql.
-- Kept outside migrations/ so tooling never applies it automatically.
-- Run in the Supabase SQL editor only if 0003 breaks something. It restores
-- Supabase's default grants; note that step 1 re-opens shared_reports to
-- the public anon key, so re-apply 0003 as soon as the problem is fixed.

-- 1. shared_reports row level security
ALTER TABLE public.shared_reports DISABLE ROW LEVEL SECURITY;

-- 2. Signup trigger function
ALTER FUNCTION public.handle_new_user() RESET search_path;
GRANT EXECUTE ON FUNCTION public.handle_new_user() TO PUBLIC, anon, authenticated;

-- 3. Signed-out (anon) access, as Supabase grants it by default
GRANT ALL ON ALL TABLES IN SCHEMA public TO anon;
GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO anon;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO anon;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public GRANT ALL ON TABLES TO anon;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public GRANT ALL ON SEQUENCES TO anon;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public GRANT EXECUTE ON FUNCTIONS TO anon;

-- 4. Realtime publication
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_publication_tables
        WHERE pubname = 'supabase_realtime' AND schemaname = 'public' AND tablename = 'scans'
    ) THEN
        ALTER PUBLICATION supabase_realtime DROP TABLE public.scans;
    END IF;
END $$;

-- Rolling back 0002 as well (drops the three research tables and any rows
-- indexed into them) is only needed if those tables themselves cause trouble:
-- DROP TABLE IF EXISTS public.model_outputs, public.model_versions, public.research_experiments;
