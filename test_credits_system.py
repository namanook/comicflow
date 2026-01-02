import os
import sys
from bson import ObjectId
from pymongo import MongoClient
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add the current directory to sys.path so we can import app
sys.path.append(os.getcwd())

from app.config import Config
from app.services.credit_service import CreditService

def test_credit_flow():
    print("🚀 Starting Credit System Test...")
    
    # Initialize service
    cs = CreditService()
    
    # 1. Find a test user
    client = MongoClient(Config.MONGO_URI)
    db = client[Config.AUTH_MONGO_DB]
    user = db.users.find_one()
    
    if not user:
        print("❌ Error: No user found in the database to test with.")
        return

    user_id = str(user['_id'])
    initial_credits = user.get('credits', 0)
    print(f"👤 Testing with User: {user.get('name', 'Unknown')} ({user_id})")
    print(f"💰 Initial Credits: {initial_credits}")

    # Ensure user has enough credits for test
    if initial_credits < 50:
        print("⚠️ User has low credits. Resetting to 5000 for testing...")
        db.users.update_one({"_id": user['_id']}, {"$set": {"credits": 5000}})
        initial_credits = 5000

    # 2. Test Check Credits
    test_amount = 40
    can_afford = cs.check_credits(user_id, test_amount)
    print(f"🔍 Check if can afford {test_amount}: {can_afford}")

    # 3. Test Deduction and Logging
    print(f"💸 Attempting to deduct {test_amount} credits for 'Story Generation Test'...")
    success = cs.deduct_credits_and_log(
        user_id=user_id,
        amount=test_amount,
        service="Story Generation Test",
        reference_id="test_ref_123",
        metadata={"test": True}
    )

    if success:
        print("✅ Deduction successful!")
    else:
        print("❌ Deduction failed!")
        return

    # 4. Verify Final Balance
    final_credits = cs.get_user_credits(user_id)
    print(f"💰 Final Credits: {final_credits}")
    
    if final_credits == initial_credits - test_amount:
        print("🎯 Balance math is correct!")
    else:
        print(f"❌ Balance mismatch! Expected {initial_credits - test_amount}")

    # 5. Verify Transaction Log
    log = db.credit_transactions.find_one({"userId": ObjectId(user_id), "service": "Story Generation Test"})
    if log:
        print("📄 Transaction log found in MongoDB!")
        print(f"   Amount: {log.get('amount')}, Service: {log.get('service')}, Balance After: {log.get('balanceAfter')}")
    else:
        print("❌ Transaction log NOT found!")

    print("\n✨ Credit System Test Complete!")

if __name__ == "__main__":
    test_credit_flow()
