import datetime
from typing import Dict, Any, Optional
from bson import ObjectId
from flask import g
from pymongo import ReturnDocument # Needed for atomic state retrieval
from app.config import Config
from app.middleware.auth import get_auth_db

class CreditService:
    def __init__(self):
        self.db = get_auth_db()

    def get_user_credits(self, user_id: str) -> int:
        """Get the current credit balance of a user from the 'xelta' (auth) database."""
        user = self.db.users.find_one({"_id": ObjectId(user_id)})
        if not user:
            return 0
        return user.get("credits", 0)

    def check_credits(self, user_id: str, required_amount: int) -> bool:
        """Check if a user has enough credits."""
        if not Config.ENABLE_CREDIT_SYSTEM:
            return True
        
        balance = self.get_user_credits(user_id)
        return balance >= required_amount

    def deduct_credits_and_log(
        self, 
        user_id: str, 
        amount: int, 
        service: str, 
        reference_id: str, 
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Deduct credits from user and log the transaction.
        Uses atomic find_one_and_update to prevent race conditions and ensure 
        data integrity even under heavy concurrent load. I.e., Bank-Grade logic.
        """
        if not Config.ENABLE_CREDIT_SYSTEM:
            return {"status": "disabled"}

        # 1. ATOMIC UPDATE + RETURN OLD DOC (Bank-Grade Shield)
        # This checks for balance and deducts in a single clock cycle at the DB level.
        result = self.db.users.find_one_and_update(
            {"_id": ObjectId(user_id), "credits": {"$gte": amount}},
            {
                "$inc": {"credits": -amount, "totalCreditsUsed": amount},
                "$currentDate": {"updatedAt": True}
            },
            return_document=ReturnDocument.BEFORE # Get the state BEFORE deduction for perfect logging
        )

        if not result:
            # If we reach here, either the user doesn't exist or they hit zero credits 
            # while this request was processing.
            current_balance = self.get_user_credits(user_id)
            raise Exception(f"Insufficient credits. Required: {amount}, Available: {current_balance}")

        balance_before = result.get("credits", 0)
        balance_after = balance_before - amount

        # 2. Log Transaction (Audit Trail)
        transaction = {
            "userId": ObjectId(user_id),
            "type": "deduction",
            "amount": amount,
            "balanceBefore": balance_before,
            "balanceAfter": balance_after,
            "service": service,
            "referenceId": reference_id,
            "status": "completed",
            "metadata": metadata or {},
            "createdAt": datetime.datetime.utcnow()
        }
        
        tx_result = self.db.credit_transactions.insert_one(transaction)

        print(f"💰 {service} charged {amount} to {user_id}. New balance: {balance_after}")

        return {
            "success": True,
            "transaction_id": str(tx_result.inserted_id),
            "amount_deducted": amount,
            "balance_after": balance_after
        }


credits = CreditService()
