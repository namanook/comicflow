"""Rate limiting configuration with Redis fallback."""
import os
import logging
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

logger = logging.getLogger("comic_flow.limiter")

# Try to use Redis if available, otherwise fall back to memory
redis_uri = os.getenv("REDIS_URL")

if redis_uri:
    # Production with Redis
    storage_uri = redis_uri
    logger.info(f"Rate limiter using Redis: {redis_uri}")
else:
    # Development or when Redis not available - use memory
    storage_uri = "memory://"
    logger.warning("Rate limiter using in-memory storage (not recommended for production with multiple workers)")

limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=storage_uri,
    default_limits=["200 per minute"],
    strategy="fixed-window",
    # Don't fail the entire request if rate limiter has issues
    swallow_errors=True
)


def init_limiter(app):
    """Initialize rate limiter with the flask app."""
    limiter.init_app(app)
    logger.info("Rate limiter initialized successfully")
