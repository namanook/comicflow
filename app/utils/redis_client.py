import os
import redis
import logging

logger = logging.getLogger("comic_flow.redis")

redis_uri = os.getenv("REDIS_URL")

if redis_uri:
    try:
        redis_client = redis.from_url(redis_uri, decode_responses=True)
        # Test connection
        redis_client.ping()
        logger.info(f"Redis client connected to {redis_uri}")
    except Exception as e:
        logger.warning(f"Failed to connect to Redis: {e}. Falling back to mock.")
        class MockRedis:
            def delete(self, *args, **kwargs): pass
            def get(self, *args, **kwargs): return None
            def set(self, *args, **kwargs): pass
            def ping(self): return True
        redis_client = MockRedis()
else:
    logger.warning("REDIS_URL not set. Using mock Redis.")
    class MockRedis:
        def delete(self, *args, **kwargs): pass
        def get(self, *args, **kwargs): return None
        def set(self, *args, **kwargs): pass
        def ping(self): return True
    redis_client = MockRedis()
