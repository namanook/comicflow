"""Middleware for credit system validation."""
from functools import wraps
from typing import Any, Callable

from flask import g, jsonify

from app.config import Config
from app.services.credit_service import credits


def require_credits(amount: int) -> Callable:
    """
    Decorator to require minimum credit balance before executing route.

    Args:
        amount: Minimum credits required.

    Returns:
        Decorated function.

    Note:
        Must be used after @require_jwt_auth decorator.
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def decorated_function(*args: Any, **kwargs: Any) -> Any:
            if not Config.ENABLE_CREDIT_SYSTEM:
                return func(*args, **kwargs)

            # g.user_id and g.user_token are set by the @require_jwt_auth middleware
            user_id = getattr(g, 'user_id', None)
            user_token = getattr(g, 'user_token', None)
            
            if not user_id:
                return jsonify({
                    "message": "User context missing.",
                    "success": False
                }), 500

            balance = credits.get_user_credits(user_id, auth_token=user_token)

            if balance < amount:
                return jsonify({
                    "success": False,
                    "message": "Insufficient credits",
                    "required": amount,
                    "available": balance,
                    "error_code": "INSUFFICIENT_CREDITS"
                }), 402  # Payment Required

            return func(*args, **kwargs)

        return decorated_function

    return decorator
