import os

from httpx import Timeout
from supabase import Client, ClientOptions, create_client

url: str = os.environ.get("SUPABASE_URL", "")
key: str = os.environ.get("SUPABASE_SERVICE_KEY", "")

# Initialize the Supabase client
# Uses SERVICE_KEY to bypass RLS for admin tasks (if needed) but primarily
# we should rely on RLS and potentially pass user tokens if we were using
# Supabase Auth on frontend fully. For now, backend acts as trusted admin.
#
# The library would wait two minutes for an answer. Nobody watches a page that long, and every
# waiting request keeps a connection of the website busy.
supabase: Client = create_client(url, key, options=ClientOptions(postgrest_client_timeout=Timeout(15, connect=5)))


def keep_connections_open(client: Client) -> None:
    short = client.postgrest.session
    client.postgrest.session = Connections(
        base_url=short.base_url, headers=short.headers, timeout=short.timeout, follow_redirects=True, http2=True,
        limits=KEEP_OPEN)
    short.close()


keep_connections_open(supabase)


def user_auth():
    """Auth calls that sign a person in, on a client of their own.

    Signing in replaces the client's credentials with that person's token. On
    the shared client above, every later query from every account would then run
    as whoever signed in last.
    """
    options = ClientOptions(auto_refresh_token=False, persist_session=False)
    return create_client(url, key, options=options).auth
