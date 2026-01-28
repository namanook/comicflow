import os
import jwt
import logging
from dotenv import load_dotenv

# Load env
load_dotenv()

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("audit_user")

try:
    from app.services.session import SessionLocal, init_db
    from app.models.user_credit_balance import UserCreditBalance
    from app.models.credit_transaction import CreditTransaction
    from app.models.user import User
except ImportError as e:
    print(f"❌ Import Error: {e}")
    exit(1)

def audit_user_by_token(token):
    print("\n--- 🔍 Real User Audit ---")
    
    # 1. Decode JWT
    try:
        payload = User.verify_token(token)
        user_id = payload.get("id")
        email = payload.get("email")
        print(f"✅ Token Verified. Email: {email}")
        print(f"✅ Extracted User ID: {user_id}")
    except Exception as e:
        print(f"❌ JWT Verification Failed: {e}")
        return

    # 2. Connect to DB
    if not init_db():
        return

    session = SessionLocal()
    try:
        # 3. Check Balance Table
        balance_row = session.query(UserCreditBalance).filter_by(user_id=user_id).one_or_none()
        if balance_row:
            print(f"\n📊 [Balance Table]")
            print(f"   - Current Balance: {balance_row.balance}")
            print(f"   - Record Version: {balance_row.version}")
            print(f"   - Last Updated: {balance_row.updated_at}")
        else:
            print(f"\n⚠️ User {user_id} has no entry in the balance table yet.")

        # 4. Check Transaction Ledger
        transactions = session.query(CreditTransaction).filter_by(user_id=user_id).order_by(CreditTransaction.created_at.desc()).limit(5).all()
        
        if transactions:
            print(f"\n📑 [Last 5 Ledger Entries]")
            for tx in transactions:
                print(f"   - {tx.created_at} | {tx.reason:<10} | {tx.direction:<6} | {tx.credits:>5} credits | Ref: {tx.reference_id}")
        else:
            print(f"\n📑 No transaction history found for this user.")

    except Exception as e:
        print(f"❌ DB Query Failed: {e}")
    finally:
        session.close()
        print("\n--- 🏁 Audit Finished ---\n")

if __name__ == "__main__":
    TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpZCI6ImZmYzdkMzMxLThhNmQtNGYyYy1hYTBmLTg0YzVkOGE3YjFiNSIsImVtYWlsIjoibmFtYW5ndXB0YTEzY0BnbWFpbC5jb20iLCJyb2xlIjoiVVNFUiIsImlhdCI6MTc2OTUwOTExNiwiZXhwIjoxNzcwODA1MTE2fQ.dRQLYrsbop7RpZfQj0wLZv11mKhgbsBZ9RJvq6OnxIk"
    audit_user_by_token(TOKEN)
