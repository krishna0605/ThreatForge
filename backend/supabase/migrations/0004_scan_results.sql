-- The full result of a scan, its review, and a read-only browser.
-- Safe to re-run, and safe to apply while the app is in use: the backend keeps
-- results in scans.options until these columns exist, then notices them within
-- five minutes. Undo with rollbacks/0004_scan_results_rollback.sql.

-- 1. What every check found, and the score and verdict that follow from it.
--    Scans from before this have none, and the app shows them as not rated.
ALTER TABLE public.scans
    ADD COLUMN IF NOT EXISTS analysis JSONB,
    ADD COLUMN IF NOT EXISTS score SMALLINT CHECK (score BETWEEN 0 AND 100),
    ADD COLUMN IF NOT EXISTS verdict TEXT
        CHECK (verdict IN ('clean', 'suspicious', 'malicious', 'incomplete')),
    ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS review_note TEXT CHECK (char_length(review_note) <= 1000);

-- Move over what was kept in the options until now, so that lists show it too.
UPDATE public.scans SET
    analysis = options -> 'result',
    score = (options #>> '{result,score}')::SMALLINT,
    verdict = options #>> '{result,verdict}',
    reviewed_at = (options #>> '{review,at}')::TIMESTAMPTZ,
    review_note = options #>> '{review,note}',
    options = options - 'result' - 'review'
WHERE analysis IS NULL AND options ? 'result';

-- Text found in a file used to be filed under entropy. It has a type of its own now.
UPDATE public.findings SET finding_type = 'strings'
WHERE finding_type = 'entropy' AND details ? 'strings';

-- 2. The browser signs people in and listens for changes to their scans. It
--    never writes to a table: every change goes through the backend, which uses
--    the service key. Without this, a signed-in person could call the database
--    directly and give a scan another verdict, or give themselves another role.
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM authenticated;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO authenticated;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public REVOKE ALL ON TABLES FROM authenticated;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public GRANT SELECT ON TABLES TO authenticated;

-- 3. Sign-in secrets stay in the backend, even for the person they belong to.
REVOKE SELECT ON public.profiles FROM authenticated;
GRANT SELECT (id, email, display_name, avatar_url, mfa_enabled, role, created_at, updated_at)
    ON public.profiles TO authenticated;

-- 4. Passwords are checked by Supabase Auth. The copies kept here were never read.
UPDATE public.profiles SET password_hash = NULL WHERE password_hash IS NOT NULL;
