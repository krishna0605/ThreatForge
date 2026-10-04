-- Rollback for migrations/0004_scan_results.sql.
-- Kept outside migrations/ so tooling never applies it automatically.
-- Run in the Supabase SQL editor only if 0004 breaks something. It gives
-- signed-in people Supabase's default access back, so re-apply 0004 as soon as
-- the problem is fixed. Row level security still limits them to their own rows.

GRANT ALL ON ALL TABLES IN SCHEMA public TO authenticated;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public GRANT ALL ON TABLES TO authenticated;

-- The new columns stay: earlier versions of the app ignore them, and dropping
-- them deletes the results and notes of every scan made since. Only if they
-- themselves cause trouble, and after a backup:
-- ALTER TABLE public.scans DROP COLUMN analysis, DROP COLUMN score, DROP COLUMN verdict,
--     DROP COLUMN reviewed_at, DROP COLUMN review_note;
