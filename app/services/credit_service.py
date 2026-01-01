import datetime
from typing import Dict, Any, Optional
from bson import ObjectId
from flask import g
from app.config import Config
from app.middleware.auth import get_auth_db

class CreditService:
    def __init__(self):
        self.db = get_auth_db()

    def get_user_credits(self, user_id: str) -> int:
        """Get the current credit balance of a user."""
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
        Uses atomic $inc to prevent race conditions.
        """
        if not Config.ENABLE_CREDIT_SYSTEM:
            return {"status": "disabled"}

        # Get balance before for logging
        user = self.db.users.find_one({"_id": ObjectId(user_id)})
        if not user:
            raise Exception(f"User {user_id} not found in auth database")
        
        balance_before = user.get("credits", 0)
        
        # 1. Update User Balance Atomically
        result = self.db.users.update_one(
            {"_id": ObjectId(user_id), "credits": {"$gte": amount}},
            {"$inc": {"credits": -amount, "totalCreditsUsed": amount}}
        )

        if result.modified_count == 0:
            current_balance = self.get_user_credits(user_id)
            raise Exception(f"Insufficient credits. Required: {amount}, Available: {current_balance}")

        balance_after = balance_before - amount

        # 2. Log Transaction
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

        return {
            "success": True,
            "transaction_id": str(tx_result.inserted_id),
            "amount_deducted": amount,
            "balance_after": balance_after
        }


credits = CreditService()
