from functools import wraps
from flask import request, jsonify, g
from pymongo import MongoClient
from bson import ObjectId
from datetime import datetime
from app.config import Config

# Connection for Auth specifically (xelta-dev)
def get_auth_db():
    client = MongoClient(Config.MONGO_URI)
    return client[Config.AUTH_MONGO_DB]

def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        
        # 1. PRIMARY: Check for X-Session-Token (frontend preference)
        if 'X-Session-Token' in request.headers:
            token = request.headers['X-Session-Token']
        
        # 2. FALLBACK: Check for standard Authorization: Bearer <token>
        if not token and 'Authorization' in request.headers:
            auth_header = request.headers['Authorization']
            if auth_header.startswith('Bearer '):
                token = auth_header.split(" ")[1]

        # 3. DEBUG BYPASS: Only if NO token is provided and we are in DEBUG mode
        if not token and Config.DEBUG:
            g.user_id = "692403bd956fdfc6228647a4" # Using Naman's ID for local testing
            print(f"⚠️ DEBUG MODE (No Token): Using test user_id {g.user_id}")
            return f(*args, **kwargs)
        
        if not token:
            return jsonify({
                'message': 'Authentication token is missing. Provide either X-Session-Token or Authorization header.', 
                'success': False
            }), 401

        try:
            db = get_auth_db()
            
            # Verify Session in user_sessions
            session = db.user_sessions.find_one({
                "sessionToken": token,
                "isActive": True,
                "expiresAt": {"$gt": datetime.utcnow()}
            })
            
            if not session:
                return jsonify({'message': 'Invalid or expired session', 'success': False}), 401
            
            user_id = session.get("userId")
            if not user_id:
                return jsonify({'message': 'Session does not contain a user mapping', 'success': False}), 401
            
            # Ensure user_id is an ObjectId for the users collection query
            if isinstance(user_id, str):
                try:
                    user_id_obj = ObjectId(user_id)
                except:
                    return jsonify({'message': 'Invalid User ID format in session', 'success': False}), 401
            else:
                user_id_obj = user_id

            # Verify User in users collection
            user = db.users.find_one({
                "_id": user_id_obj,
                "isActive": True
            })
            
            if not user:
                return jsonify({'message': 'User is inactive or does not exist', 'success': False}), 401
                
            # Set global user_id (string version for consistent app usage)
            g.user_id = str(user_id_obj)
            
        except Exception as e:
            print(f"❌ Auth error: {e}")
            return jsonify({'message': 'Authentication failed due to server error', 'success': False}), 500

        return f(*args, **kwargs)

    return decorated
