from functools import wraps
from flask import request, jsonify, g
import jwt
import os

def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        
        # Check Authorization header
        if 'Authorization' in request.headers:
            auth_header = request.headers['Authorization']
            if auth_header.startswith('Bearer '):
                token = auth_header.split(" ")[1]
        
        if not token:
            # Fallback: Check if user_id is in body (for dev/testing without token)
            # CAUTION: In strictly secure prod, remove this fallback
            if request.is_json:
                data = request.get_json(silent=True)
                if data and data.get('user_id'):
                    g.user_id = data.get('user_id')
                    return f(*args, **kwargs)
            
            return jsonify({'message': 'Token is missing'}), 401

        try:
            # Decode token
            # In production, verify signature with JWT_SECRET from env
            # For now, we'll extract payload without verification if secret is missing,
            # or use secret if provided.
            secret = os.getenv('JWT_SECRET')
            
            if secret:
                data = jwt.decode(token, secret, algorithms=["HS256"])
            else:
                # Warning: Unverified decoding (only for dev/internal if trusted)
                print("⚠️ JWT_SECRET not set, decoding without verification")
                data = jwt.decode(token, options={"verify_signature": False})
                
            current_user_id = data.get('user_id') or data.get('sub') or data.get('_id')
            
            if not current_user_id:
                return jsonify({'message': 'Token invalid: no user_id found'}), 401
                
            g.user_id = str(current_user_id)
            
        except jwt.ExpiredSignatureError:
            return jsonify({'message': 'Token has expired'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'message': 'Token is invalid'}), 401
        except Exception as e:
            print(f"Auth error: {e}")
            return jsonify({'message': 'Authentication failed'}), 401

        return f(*args, **kwargs)

    return decorated
