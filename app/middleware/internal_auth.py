"""
Internal Service Authentication Middleware for Comic Flow.
Allows service-to-service requests using X-Internal-Key instead of JWT.
Matches exactly the logic provided in the reference snippet.
"""
import logging
import functools
from flask import request, jsonify

from app.config import Config

logger = logging.getLogger("comic_flow.internal_auth")

def require_internal_service(f):
    """
    Flask Decorator for internal service authentication.
    
    Validates X-Internal-Key header matches INTERNAL_SERVICE_KEY.
    Used for service-to-service requests only.
    """
    @functools.wraps(f)
    def decorated_function(*args, **kwargs):
        # Extract X-Internal-Key (Werkzeug headers are case-insensitive)
        provided_key = request.headers.get('internal-service-key')
        
        if not provided_key:
            logger.warning("[INTERNAL_AUTH] ❌ Missing X-Internal-Key header")
            return jsonify({
                "success": False,
                "message": "Forbidden: Missing X-Internal-Key header"
            }), 403
        
        internal_key = Config.INTERNAL_SERVICE_KEY
        if not internal_key:
            logger.error("[INTERNAL_AUTH] ❌ INTERNAL_SERVICE_KEY not configured in environment")
            return jsonify({
                "success": False,
                "message": "Internal Server Error: Auth configuration missing"
            }), 500
        
        # Validate key matches (stripped to handle potential env whitespace)
        if provided_key.strip() != internal_key.strip():
            logger.warning("[INTERNAL_AUTH] ❌ Invalid X-Internal-Key provided")
            return jsonify({
                "success": False,
                "message": "Forbidden: Invalid X-Internal-Key"
            }), 403
        
        logger.info("[INTERNAL_AUTH] ✅ Internal service authenticated")
        return f(*args, **kwargs)
        
    return decorated_function
