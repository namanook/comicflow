"""
JWT Authentication Middleware for Flask.
Stateless authentication - all user data comes from JWT payload.
Matches exactly the logic and flow provided in the reference snippet.
"""
import os
import logging
from functools import wraps
from typing import Callable, Any, Union, Tuple

from flask import request, jsonify, g, Response
import jwt

from app.config import Config

logger = logging.getLogger("comic_flow.jwt_auth")

def require_jwt_auth(f: Callable) -> Callable:
    """
    Decorator for stateless JWT authentication.
    
    Flow:
    1. Extract JWT from Header (Bearer or Raw) or 'token' cookie
    2. Verify JWT signature (no DB lookup)
    3. Extract user data from JWT payload
    4. Attach to g.user and g.user_id
    """
    @wraps(f)
    def decorated(*args: Any, **kwargs: Any) -> Union[Response, Tuple[Response, int], Any]:
        # Skip auth for OPTIONS (CORS preflight)
        if request.method == "OPTIONS":
            return f(*args, **kwargs)
        
        # Step 1: Extract JWT from Header or Cookie
        auth_header = request.headers.get('Authorization')
        token = None
        
        if auth_header:
            # Option 1: Bearer Standard
            if auth_header.startswith("Bearer "):
                token = auth_header.replace("Bearer ", "", 1)
                logger.debug("[AUTH] 🔑 Token extracted from Authorization Bearer header")
            # Option 2: Raw Token Fallback
            else:
                token = auth_header
                logger.debug("[AUTH] 🔑 Token extracted from raw Authorization header")
        
        # Option 3: X-Session-Token (Added for frontend compatibility)
        if not token:
            token = request.headers.get('X-Session-Token')
            if token:
                logger.debug("[AUTH] 🔑 Token extracted from X-Session-Token header")

        # Option 4: Cookie Fallback
        if not token:
            token = request.cookies.get('token')
            if token:
                logger.debug("[AUTH] 🍪 Token extracted from cookies")
        
        if not token:
            logger.warning("[AUTH] ❌ No JWT token found in headers or cookies")
            return jsonify({
                "success": False,
                "message": "Authentication required. Please provide a token in Authorization header or cookies."
            }), 401
        
        jwt_secret = os.getenv('JWT_SECRET')
        jwt_algorithm = os.getenv('JWT_ALGORITHM', 'HS256')
        
        if not jwt_secret:
            logger.error("[AUTH] ❌ JWT_SECRET not configured")
            return jsonify({
                "success": False,
                "message": "Server authentication configuration error."
            }), 500
        
        try:
            # Step 2: Verify JWT signature and decode
            payload = jwt.decode(token, jwt_secret, algorithms=[jwt_algorithm])
            logger.debug("[AUTH] ✅ JWT decoded successfully")
            
            # Step 3: Extract user ID (support both 'id' and 'userId')
            user_id = payload.get('id') or payload.get('userId')
            
            if not user_id:
                logger.error("[AUTH] ❌ JWT payload missing user ID")
                return jsonify({
                    "success": False,
                    "message": "Invalid token payload. User ID not found."
                }), 401
            
            # Step 4: Build user data from JWT payload (stateless)
            user_data = {
                'id': str(user_id),
                '_id': str(user_id),
                'userId': str(user_id),
                'email': payload.get('email'),
                'role': payload.get('role', 'USER'),
                'userName': payload.get('userName'),
                'firstName': payload.get('firstName'),
                'lastName': payload.get('lastName'),
                'isActive': payload.get('isActive', True),
                'emailVerified': payload.get('emailVerified', False)
            }
            
            # Attach to Flask context (equivalent of request.state)
            g.user = user_data
            g.user_id = str(user_id)
            g.user_token = token # Keep token for internal calls
            g.auth_method = 'jwt'
            
            logger.info(f"[AUTH] ✅ JWT verified, User ID: {user_id}")
            
            return f(*args, **kwargs)
            
        except jwt.ExpiredSignatureError:
            logger.warning("[AUTH] ❌ JWT token expired")
            return jsonify({
                "success": False,
                "message": "Token has expired. Please log in again."
            }), 401
            
        except jwt.InvalidTokenError as e:
            logger.warning(f"[AUTH] ❌ Invalid JWT token: {e}")
            return jsonify({
                "success": False,
                "message": "Invalid or expired token."
            }), 401
        except Exception as e:
            logger.error(f"[AUTH] ⚠️ Authentication error: {str(e)}")
            return jsonify({
                 "success": False,
                 "message": "Authentication failed."
            }), 500
            
    return decorated
