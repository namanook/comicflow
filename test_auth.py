from pymongo import MongoClient
from datetime import datetime
from bson import ObjectId
from app.config import Config

# Test MongoDB connection and session validation
token = "sess_ODk1NjU0YjIyMzM5NTg5ZWE1ODUzNGQxOmRjZjM0MTBkYTdjOTVmODUyZDE0NDM1MTU4NmJkYThkOmRlNmQyODk0NzllY2Q4MGE3ZWI4ODY5ZjY0ODUyYWY4NWY3OTAzNmRlZDljYzkyNjcyNmJkNTlhNDhlYWE3Y2M5N2M0NTAwZGMzYzRkZDk4MTkzNGU4YzEyOGMxNjk4YmVkMGM0NjU2MDI0YTU1M2FkOGRkZTM3YmY5Yjc1NmRkOGVlODMxN2RjZjNkNmFhMDYwNzM2OTAyZDYyMmQxYjkyZjQwOWYzZDY3ZTlmOGQwZGI3M2I0NmQxODA1OWQ0NzQ5ZDc0NDI0YzZhZDIzNWQ1OTEwYmFhMWU2NTUwMTAzYzEwZmE3MzVkMzA4ZGRhMWNjMWM0OGZiMTllOGQ3OGIyMmJhZmQyYWFlYWVlNzhjZjRiMWZmODI4NDY2NDMxNDQ0YTRlYjlkMmRjMDJkYzEwNmMwOGRmNjRmNGVmOTQ5YjRmOGQ2OTNlMjFkZDY3MWYxNzdlMzYzOWY0OGY0Zjk4ZTQ1ODY5ZTAxNmIxYjZkMWEzMDBlYTMxMzQwZDY2MmQ4ZDNiZTQ5ZTRkYzcyMDQwYjk5ZTQ2YjUwNzIxNmU2Y2QyYzc2MWJhYmFiN2U2ZjA0MzQ4YmFmYjU4NzI0YjhkZDgxMDU3MmFlYjRmYThhMTA5N2E2ZTM0ODk4NmQyYjc4Mzc4OGEzMzE2ZTE4MTY1MDZkZGU4Y2I5M2Q3OWIzZDk3OTE5M2YwOGNkMDdmZjAyZTRkMGUzZjE4MDVjZjU2NzcwNmFjMTI5YTExN2UwYjg0YTg2ZThlYzlmMmVmZTZiODUwNDA4MzBjNWNjYTk2NmI0Y2E5NzZlZjg5NDQxMTk3YWVkYTVlOTVlNmNjMjY2ZGVkMjcxOTMxZTI5MDFmNDBjNzQwZjZiYmMxMmFjYzQ1ZjI3YjYwZjFlYTM1ZmRiOGUwYTEwNjgzMTBmMTMxODQyNjRjMg=="

print("🔍 Testing Auth Flow...")
print(f"Token: {token[:50]}...")
print()

try:
    client = MongoClient(
        Config.MONGO_URI,
        serverSelectionTimeoutMS=5000,
        connectTimeoutMS=5000,
        socketTimeoutMS=5000
    )
    db = client[Config.AUTH_MONGO_DB]
    
    print(f"✅ Connected to MongoDB")
    print(f"📦 Database: {Config.AUTH_MONGO_DB}")
    print()
    
    # Check session
    print("🔎 Looking for session...")
    session = db.user_sessions.find_one({
        "sessionToken": token,
        "isActive": True,
        "expiresAt": {"$gt": datetime.utcnow()}
    })
    
    if not session:
        print("❌ Session not found or expired")
        
        # Try without time check
        session_any = db.user_sessions.find_one({"sessionToken": token})
        if session_any:
            print(f"⚠️ Session exists but:")
            print(f"   isActive: {session_any.get('isActive')}")
            print(f"   expiresAt: {session_any.get('expiresAt')}")
            print(f"   Current time: {datetime.utcnow()}")
        else:
            print("❌ Session token not found in database at all")
    else:
        print("✅ Session found!")
        print(f"   User ID: {session.get('userId')}")
        print(f"   Expires: {session.get('expiresAt')}")
        print()
        
        # Check user
        user_id = session.get("userId")
        if isinstance(user_id, str):
            user_id_obj = ObjectId(user_id)
        else:
            user_id_obj = user_id
            
        print("🔎 Looking for user...")
        user = db.users.find_one({
            "_id": user_id_obj,
            "isActive": True
        })
        
        if not user:
            print("❌ User not found or inactive")
            # Try without isActive check
            user_any = db.users.find_one({"_id": user_id_obj})
            if user_any:
                print(f"⚠️ User exists but:")
                print(f"   isActive: {user_any.get('isActive')}")
                print(f"   Name: {user_any.get('name')}")
            else:
                print("❌ User not found in database")
        else:
            print("✅ User found!")
            print(f"   Name: {user.get('name')}")
            print(f"   Email: {user.get('email')}")
            print()
            print("🎉 AUTH SHOULD WORK!")
            
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
