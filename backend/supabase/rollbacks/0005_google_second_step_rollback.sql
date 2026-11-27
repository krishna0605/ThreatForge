-- Rollback for migrations/0005_google_second_step.sql.
-- Kept outside migrations/ so tooling never applies it automatically.
-- Run in the Supabase SQL editor only if 0005 breaks something, and only after the version of
-- the app from before 0005 is running again. That version asks everyone with a second step for
-- the code, also after Google, so nobody loses protection. Only the choices are lost.

ALTER TABLE public.security_preferences DROP COLUMN IF EXISTS google_second_step;
