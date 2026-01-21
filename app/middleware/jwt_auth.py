"""
JWT Authentication Middleware for Flask.
Provides decorator for stateless cookie-based JWT authentication.
"""
import logging
from functools import wraps
from typing import Callable, Any, Union, Tuple

from flask import request, jsonify, g, Response
import jwt

from app.models.user import User

logger = logging.getLogger("comic_flow.jwt_auth")


def require_jwt_auth(f: Callable) -> Callable:
    """
    Decorator for stateless JWT authentication via cookies.
    
    Flow:
    1. Extract JWT from 'token' cookie
    2. Verify JWT signature
    3. Extract user data from JWT payload (no DB lookup)
    4. Attach to g.user and g.user_id
    
    Note: This is stateless - all user data comes from JWT payload.
    No database or Redis lookups performed.
    
    Args:
        f: Function to decorate
        
    Returns:
        Decorated function
        
    Usage:
        @require_jwt_auth
        def protected_route():
            user_id = g.user_id
            user_email = g.user['email']
            ...
    """
    @wraps(f)
    def decorated(*args: Any, **kwargs: Any) -> Union[Response, Tuple[Response, int], Any]:
        # Step 1: Extract JWT from cookie or Authorization header
        token = request.cookies.get('token')
        
        # Fallback to Authorization header if no cookie
        if not token:
            auth_header = request.headers.get('Authorization')
            if auth_header:
                if auth_header.startswith('Bearer '):
                    # Strip "Bearer " prefix (7 characters)
                    token = auth_header[7:]
                    logger.debug("[JWT_AUTH] ✅ JWT token found in Authorization header (Bearer)")
                else:
                    # Raw token fallback
                    token = auth_header
                    logger.debug("[JWT_AUTH] ✅ JWT token found in Authorization header (Raw)")
        
        if not token:
            logger.warning("[JWT_AUTH] ❌ No JWT token in cookies or Authorization header")
            return jsonify({
                'success': False,
                'message': 'Authentication required. No token provided.'
            }), 401
        
        try:
            # Step 2: Verify JWT and extract payload
            decoded = User.verify_token(token)
            logger.info("[JWT_AUTH] ✅ JWT decoded successfully")
            
            # Step 3: Extract user ID (support both 'id' and 'userId')
            user_id = decoded.get('id') or decoded.get('userId')
            
            if not user_id:
                logger.error("[JWT_AUTH] ❌ JWT payload missing user ID")
                return jsonify({
                    'success': False,
                    'message': 'Invalid token payload. User ID not found.'
                }), 401
            
            logger.info("[JWT_AUTH] User ID from JWT: %s", user_id)
            
            # Step 4: Build user data from JWT payload (stateless)
            user_data = {
                'id': str(user_id),
                '_id': str(user_id),
                'userId': str(user_id),
                'email': decoded.get('email'),
                'role': decoded.get('role', 'USER'),
                'userName': decoded.get('userName'),
                'firstName': decoded.get('firstName'),
                'lastName': decoded.get('lastName'),
                'isActive': decoded.get('isActive', True),
                'emailVerified': decoded.get('emailVerified', False)
            }
            
            # Step 5: Attach to Flask context
            g.user = user_data
            g.user_id = str(user_id)
            g.user_token = token  # Store original token for external API calls
            g.auth_method = 'jwt'
            
            logger.info("[JWT_AUTH] ✅ JWT verified, User ID: %s", g.user_id)
            
            # Call the original function
            return f(*args, **kwargs)
            
        except jwt.ExpiredSignatureError:
            logger.warning("[JWT_AUTH] ❌ JWT token expired")
            return jsonify({
                'success': False,
                'message': 'Token has expired. Please log in again.'
            }), 401
            
        except jwt.InvalidTokenError as e:
            logger.warning("[JWT_AUTH] ❌ Invalid JWT token: %s", str(e))
            return jsonify({
                'success': False,
                'message': 'Invalid or expired token.'
            }), 401
            
        except ValueError as e:
            # JWT_SECRET not configured
            logger.error("[JWT_AUTH] ⚠️ Configuration error: %s", str(e))
            return jsonify({
                'success': False,
                'message': 'Server configuration error.'
            }), 500
            
        except Exception as e:
            logger.error("[JWT_AUTH] ⚠️ Authentication error: %s", str(e))
            return jsonify({
                'success': False,
                'message': 'Authentication failed.'
            }), 500
    
    return decorated
