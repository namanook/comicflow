import jwt
import datetime

# Configuration
JWT_SECRET = "e5ca8a6d4e3a0154f471b9fd70a6ce6d45dfaff9b71be0b1fa30518d58ff340455106cac6188a6064b25c84b2c3a311758838016b0c778c24c27a658c666c60de"
JWT_ALGORITHM = "HS256"

def generate_prod_token(user_id="test_user_789", email="test@xelta.ai"):
    payload = {
        "id": user_id,
        "email": email,
        "role": "USER",
        "exp": datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=24)
    }
    
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return token

if __name__ == "__main__":
    token = generate_prod_token()
    print("\n--- TEST TOKEN FOR COMIC.XELTA.AI ---")
    print(token)
    print("--------------------------------------\n")
