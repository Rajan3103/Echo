import redis.asyncio as redis
from redis.exceptions import RedisError
from fastapi_limiter import FastAPILimiter
from app.core.config import settings
from app.core.logging import logger

async def init_rate_limiting():
    redis_instance = redis.from_url(settings.REDIS_URL, encoding="utf-8", decode_responses=True)
    try:
        await FastAPILimiter.init(redis_instance)
    except (RedisError, OSError) as e:
        # Routes that depend on RateLimiter will still raise until Redis is available
        logger.warning(f"Redis unavailable, rate limiting is not initialised: {e}")
        FastAPILimiter.redis = None
        await redis_instance.aclose()

async def close_rate_limiting():
    if FastAPILimiter.redis:
        await FastAPILimiter.close()
