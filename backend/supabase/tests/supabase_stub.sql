-- The parts of Supabase that the migrations and access rules rely on, for a
-- plain PostgreSQL server. Test databases only.
CREATE ROLE anon NOLOGIN;
CREATE ROLE authenticated NOLOGIN;
CREATE ROLE service_role NOLOGIN BYPASSRLS;

CREATE SCHEMA auth;
CREATE TABLE auth.users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email TEXT,
    raw_user_meta_data JSONB DEFAULT '{}'
);

-- Same definition Supabase uses: the signed-in user comes from the request token.
CREATE FUNCTION auth.uid() RETURNS UUID LANGUAGE sql STABLE AS $$
    SELECT (NULLIF(current_setting('request.jwt.claims', TRUE), '')::jsonb ->> 'sub')::uuid
$$;

GRANT USAGE ON SCHEMA public, auth TO anon, authenticated, service_role;

-- Supabase opens every new table to all three roles and leaves the limiting to
-- row level security, so a table without it must fail these tests.
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO anon, authenticated, service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO anon, authenticated, service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON FUNCTIONS TO anon, authenticated, service_role;

CREATE PUBLICATION supabase_realtime;
