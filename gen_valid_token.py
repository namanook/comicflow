import os
import time
import jwt
from dotenv import load_dotenv

# Load .env file
load_dotenv()

def generate_token():
    secret = os.getenv("JWT_SECRET")
    if not secret:
        print("❌ Error: JWT_SECRET not found in .env file.")
        return

    # Use a dummy mongo ID if you want, or a real one
    user_id = "6790bd554481358996fc2661" 
    
    payload = {
        "id": user_id,
        "email": "test@xelta.ai",
        "role": "USER",
        "iat": int(time.time()),
        "exp": int(time.time()) + 86400  # 24 hours
    }
    
    try:
        token = jwt.encode(payload, secret, algorithm="HS256")
        print("\n✅ GENERATED VALID TOKEN (Copy everything below):\n")
        print(token)
        print("\nMake sure to set Postman Cookie header to:")
        print(f"token={token}")
    except Exception as e:
        print(f"❌ Error encoding token: {e}")

if __name__ == "__main__":
    generate_token()
