import logging
import sys
import os

from dotenv import load_dotenv

# Ensure app imports work
sys.path.append(os.getcwd())

# Load environment variables
load_dotenv()

from app.services.credit_service import CreditService, get_user_balance, deduct_credits
from app.config import Config

# Establish logging
logging.basicConfig(level=logging.INFO)  # Show info for debugging
logger = logging.getLogger(__name__)

def test_credit_service():
    """Test the internal credits API with internal-service-key authentication."""
    
    # Test user ID (you can change this)
    user_id = "ffc7d331-8a6d-4f2c-aa0f-84c5d8a7b1b5"
    
    print(f"\n{'='*60}")
    print(f"Testing Internal Credits API")
    print(f"{'='*60}")
    print(f"Base URL: {Config.CREDIT_SERVICE_BASE_URL}")
    print(f"Internal Key: {'*' * 20}...{Config.INTERNAL_SERVICE_KEY[-10:] if Config.INTERNAL_SERVICE_KEY else 'NOT SET'}")
    print(f"User ID: {user_id}")
    print(f"{'='*60}\n")
    
    # Validate configuration
    if not Config.CREDIT_SERVICE_BASE_URL:
        print("[ERROR] CREDIT_SERVICE_BASE_URL not set in .env")
        return
    
    if not Config.INTERNAL_SERVICE_KEY:
        print("[ERROR] INTERNAL_SERVICE_KEY not set in .env")
        return
    
    service = CreditService()
    
    try:
        # Test 1: Get User Balance
        print("[1] Testing Balance Retrieval...")
        print(f"   Endpoint: {Config.CREDIT_SERVICE_BASE_URL}/service/users/credit-balance")
        print(f"   Method: POST")
        print(f"   Header: x-internal-key")
        print(f"   Body: {{'userId': '{user_id}'}}")
        
        balance = service.get_user_credits(user_id)
        print(f"   [SUCCESS] Balance Retrieved: {balance} credits\n")
        
        # Test 2: Check Credits
        print("[2] Testing Credit Check...")
        required = 40
        has_credits = service.check_credits(user_id, required)
        
        if has_credits:
            print(f"   [SUCCESS] User has enough credits for {required} credits operation")
        else:
            print(f"   [FAIL] Insufficient credits. Required: {required}, Available: {balance}")
        print()
        
        # Test 3: Deduct Credits (only if user has enough)
        if has_credits:
            print("[3] Testing Credit Deduction...")
            print(f"   Endpoint: {Config.CREDIT_SERVICE_BASE_URL}/service/users/credits-debits")
            print(f"   Method: POST")
            print(f"   Amount: -10 (negative for debit)")
            print(f"   Resource Type: comic-generation")
            
            result = service.deduct_credits_and_log(
                user_id=user_id,
                amount=10,
                service="Test Deduction",
                reference_id="test-12345"
            )
            
            if result.get("success") is not False:
                new_balance = result.get("balance_after", "unknown")
                print(f"   [SUCCESS] Credits Deducted Successfully!")
                print(f"   New Balance: {new_balance}")
            else:
                print(f"   [FAIL] Deduction Failed: {result}")
        else:
            print("[3] Skipping Deduction Test (insufficient credits)\n")
        
        print(f"\n{'='*60}")
        print("[SUCCESS] All Tests Completed!")
        print(f"{'='*60}\n")
        
    except Exception as e:
        print(f"\n[ERROR] {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_credit_service()
