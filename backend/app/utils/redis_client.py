import os
import logging
import time

logger = logging.getLogger('threatforge.redis')

REST_SECONDS = 15

# Initialize Redis client (optional — graceful if redis package not installed)
try:
    import redis

    class PatientRedis(redis.Redis):
        """Fails at once for a while after the connection broke.

        Looking for a server that is gone takes seconds, and nearly every request asks Redis
        something. Everything that uses it works without it, so nobody should wait for it.
        """
        resting_until = 0.0

        def execute_command(self, *args, **options):
            if time.monotonic() < PatientRedis.resting_until:
                raise redis.exceptions.ConnectionError('Redis could not be reached a moment ago')
            try:
                return super().execute_command(*args, **options)
            except (redis.exceptions.ConnectionError, redis.exceptions.TimeoutError):
                PatientRedis.resting_until = time.monotonic() + REST_SECONDS
                raise

    if os.getenv('FLASK_ENV') == 'testing':
        redis_client = None
    else:
        redis_url = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
        try:
            redis_client = PatientRedis.from_url(
                redis_url,
                decode_responses=True,
                socket_connect_timeout=0.5,
                socket_timeout=0.5,
                retry_on_timeout=False,
            )
            redis_client.ping()
        except Exception as e:
            logger.warning(f"Redis not available: {e}. Token revocation will be in-memory only.")
            redis_client = None
except ImportError:
    logger.warning("redis package not installed. Token revocation will be in-memory/Supabase only.")
    redis_client = None


def get_redis_client():
    return redis_client


def get_blocking_redis_client(block_timeout: float):
    """Return a client whose socket read timeout outlasts a blocking command.

    The shared client uses a 0.5s socket timeout so request paths fail fast,
    but BLPOP waits up to ``block_timeout`` seconds for data; with the shared
    client redis-py raises TimeoutError on every idle wait.
    """
    if redis_client is None:
        return None
    pool = redis_client.connection_pool
    kwargs = dict(pool.connection_kwargs)
    kwargs['socket_timeout'] = block_timeout + 5
    return redis.Redis(
        connection_pool=redis.ConnectionPool(connection_class=pool.connection_class, **kwargs)
    )
