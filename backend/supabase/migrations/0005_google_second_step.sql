-- Whether a sign-in with Google also needs a code from the app.
-- Safe to re-run, and safe to apply while the app is in use.
-- Undo with rollbacks/0005_google_second_step_rollback.sql.

ALTER TABLE public.security_preferences
    ADD COLUMN IF NOT EXISTS google_second_step BOOLEAN;

-- Until now everyone with a second step was asked for the code, also after Google.
-- For them nothing changes. The other values are the ones the app shows to people who
-- never changed anything, because the table itself has different defaults.
INSERT INTO public.security_preferences
    (user_id, session_timeout_enabled, session_timeout_minutes, ip_whitelist_enabled, google_second_step)
SELECT id, FALSE, 30, FALSE, TRUE FROM public.profiles WHERE mfa_enabled
ON CONFLICT (user_id) DO UPDATE SET google_second_step = TRUE
    WHERE security_preferences.google_second_step IS NULL;

UPDATE public.security_preferences SET google_second_step = FALSE WHERE google_second_step IS NULL;
ALTER TABLE public.security_preferences
    ALTER COLUMN google_second_step SET DEFAULT FALSE,
    ALTER COLUMN google_second_step SET NOT NULL;
