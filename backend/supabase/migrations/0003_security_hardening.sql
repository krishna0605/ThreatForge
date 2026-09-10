-- Phase 2: Supabase security advisor fixes and Realtime setup.
-- Safe to re-run. The backend talks to every table with the service key,
-- which bypasses RLS and table grants, so none of this changes backend
-- behaviour. The browser only uses Supabase Auth and a Realtime
-- subscription to public.scans (signed-in users).

-- 1. shared_reports was the only public table without row level security,
--    so anyone holding the public anon key could list every share token.
--    Only the backend reads it; RLS with no policies blocks direct access.
ALTER TABLE public.shared_reports ENABLE ROW LEVEL SECURITY;

-- 2. Signup trigger function: pin its search path (all names inside are
--    schema-qualified or built-in) and stop exposing it as a callable RPC.
--    Triggers keep firing: EXECUTE is only checked when a trigger is created.
ALTER FUNCTION public.handle_new_user() SET search_path = '';
REVOKE EXECUTE ON FUNCTION public.handle_new_user() FROM PUBLIC, anon, authenticated;

-- 3. Signed-out visitors never query tables directly; remove their access so
--    tables are not discoverable through the GraphQL or REST APIs before
--    sign-in. RLS already limits signed-in users to their own rows.
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM anon;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM anon;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public REVOKE ALL ON TABLES FROM anon;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public REVOKE ALL ON SEQUENCES FROM anon;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public REVOKE ALL ON FUNCTIONS FROM anon;

-- 4. The scan detail page subscribes to status changes on public.scans, but
--    the supabase_realtime publication had no tables, so no events arrived.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_publication_tables
        WHERE pubname = 'supabase_realtime' AND schemaname = 'public' AND tablename = 'scans'
    ) THEN
        ALTER PUBLICATION supabase_realtime ADD TABLE public.scans;
    END IF;
END $$;
