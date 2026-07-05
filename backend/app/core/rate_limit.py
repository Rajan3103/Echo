import redis.asyncio as redis
from fastapi_limiter import FastAPILimiter
from app.core.config import settings

async def init_rate_limiting():
    redis_instance = redis.from_url(settings.REDIS_URL, encoding="utf-8", decode_responses=True)
    await FastAPILimiter.init(redis_instance)
