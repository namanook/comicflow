"""Authentication middleware for Comic Flow API."""
import logging
from datetime import datetime, timezone
from functools import wraps
from typing import Any, Callable, Tuple

from bson import ObjectId
from bson.errors import InvalidId
from flask import g, jsonify, request
from pymongo import MongoClient
from pymongo.database import Database

from app.config import Config

logger = logging.getLogger("comic_flow.auth")


def get_auth_db() -> Database:
    """Get the authentication database connection."""
    client: MongoClient = MongoClient(Config.MONGO_URI)
    return client[Config.AUTH_MONGO_DB]


def require_auth(func: Callable) -> Callable:
    """
    Decorator to require authentication on API routes.

    Checks for X-Session-Token or Authorization header.
    In DEBUG mode, falls back to test user if no token provided.
    """
    @wraps(func)
    def decorated(*args: Any, **kwargs: Any) -> Any:
        token = _extract_token_from_request()

        # DEBUG BYPASS: Only if NO token is provided and we are in DEBUG mode
        if not token and Config.DEBUG:
            g.user_id = "692403bd956fdfc6228647a4"
            logger.warning("DEBUG MODE (No Token): Using test user_id %s", g.user_id)
            return func(*args, **kwargs)

        if not token:
            return jsonify({
                'message': 'Authentication token is missing.',
                'success': False
            }), 401

        auth_result = _validate_session_and_user(token)
        if auth_result is not None:
            return auth_result

        return func(*args, **kwargs)

    return decorated


def _extract_token_from_request() -> str | None:
    """Extract authentication token from request headers."""
    # PRIMARY: Check for X-Session-Token (frontend preference)
    if 'X-Session-Token' in request.headers:
        return request.headers['X-Session-Token']

    # FALLBACK: Check for standard Authorization: Bearer <token>
    auth_header = request.headers.get('Authorization', '')
    if auth_header.startswith('Bearer '):
        return auth_header.split(" ", 1)[1]

    return None


def _validate_session_and_user(token: str) -> Tuple[Any, int] | None:
    """
    Validate session token and set user_id in Flask g object.

    Returns None if validation succeeds, or error response tuple if fails.
    """
    try:
        db = get_auth_db()

        # Verify Session in user_sessions - using timezone-aware datetime
        session = db.user_sessions.find_one({
            "sessionToken": token,
            "isActive": True,
            "expiresAt": {"$gt": datetime.now(timezone.utc)}
        })

        if not session:
            return jsonify({
                'message': 'Invalid or expired session',
                'success': False
            }), 401

        user_id = session.get("userId")
        if not user_id:
            return jsonify({
                'message': 'Session does not contain a user mapping',
                'success': False
            }), 401

        # Ensure user_id is an ObjectId for the users collection query
        user_id_obj = _ensure_object_id(user_id)
        if user_id_obj is None:
            return jsonify({
                'message': 'Invalid User ID format in session',
                'success': False
            }), 401

        # Verify User in users collection
        user = db.users.find_one({
            "_id": user_id_obj,
            "isActive": True
        })

        if not user:
            return jsonify({
                'message': 'User is inactive or does not exist',
                'success': False
            }), 401

        # Set global user_id (string version for consistent app usage)
        g.user_id = str(user_id_obj)
        return None

    except Exception as err:
        logger.error("Auth error: %s", err)
        return jsonify({
            'message': 'Authentication failed due to server error',
            'success': False
        }), 500


def _ensure_object_id(user_id: Any) -> ObjectId | None:
    """Convert user_id to ObjectId if needed."""
    if isinstance(user_id, ObjectId):
        return user_id

    if isinstance(user_id, str):
        try:
            return ObjectId(user_id)
        except InvalidId:
            return None

    return None
