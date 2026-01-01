from functools import wraps
from flask import jsonify, g
from app.config import Config
from app.services.credit_service import credits

def require_credits(amount: int):
   
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not Config.ENABLE_CREDIT_SYSTEM:
                return f(*args, **kwargs)

            # g.user_id is set by the @require_auth middleware
            user_id = getattr(g, 'user_id', None)
            if not user_id:
                return jsonify({"message": "User context missing. Ensure @require_auth is above @require_credits.", "success": False}), 500

            balance = credits.get_user_credits(user_id)
            
            if balance < amount:
                return jsonify({
                    "success": False,
                    "message": "Insufficient credits",
                    "required": amount,
                    "available": balance,
                    "error_code": "INSUFFICIENT_CREDITS"
                }), 402  # 402 Payment Required

            return f(*args, **kwargs)
        return decorated_function
    return decorator
