# redis database connection set up

import redis
from app.config import get_settings


settings=get_settings()


def get_redis():
    """ function that get redis connection and inject it as depend in routes"""
    return redis.from_url(url=settings.redis_url)


