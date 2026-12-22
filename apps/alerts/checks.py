from django.conf import settings
from django.core.checks import Error, Tags, register
from redis import Redis
from redis.exceptions import RedisError


@register(Tags.caches, deploy=True)
def check_production_redis(app_configs, **kwargs):
    """Run connectivity checks only during check --deploy."""
    if settings.DEBUG:
        return []
    errors = []
    for name in ('REDIS_URL', 'CACHE_URL'):
        try:
            with Redis.from_url(
                getattr(settings, name), socket_connect_timeout=3, socket_timeout=3
            ) as client:
                client.ping()
        except (RedisError, OSError, ValueError):
            errors.append(Error(
                f'Redis connection failed for {name}.',
                hint='Verify the service, URL, credentials and TLS settings.',
                id='alerts.E001',
            ))
    return errors
