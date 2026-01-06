"""Rate limiting configuration."""
import os
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

# Setup limiter - uses Redis if available, or memory fallback
# Redis is preferred for production with multiple workers (which we use in Gunicorn)
redis_uri = os.getenv("REDIS_URL", "redis://localhost:6379")

limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=redis_uri,
    default_limits=["200 per minute"],
    strategy="fixed-window"
)


def init_limiter(app):
    """Initialize rate limiter with the flask app."""
    limiter.init_app(app)
