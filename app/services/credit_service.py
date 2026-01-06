"""Credit service for managing user credits with atomic operations."""
import datetime
import logging
from typing import Any, Dict, Optional

from bson import ObjectId
from pymongo import ReturnDocument

from app.config import Config
from app.middleware.auth import get_auth_db

logger = logging.getLogger("comic_flow.credits")


class CreditService:
    """Service for managing user credits with bank-grade atomic operations."""

    def __init__(self) -> None:
        """Initialize the credit service with database connection."""
        self.db = get_auth_db()

    def get_user_credits(self, user_id: str) -> int:
        """Get the current credit balance of a user from the auth database."""
        user = self.db.users.find_one({"_id": ObjectId(user_id)})
        if not user:
            return 0
        return int(user.get("credits", 0))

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
        data integrity even under heavy concurrent load.

        Args:
            user_id: The user's ID.
            amount: Credits to deduct.
            service: Name of the service being charged.
            reference_id: Reference ID for the transaction.
            metadata: Optional additional metadata.

        Returns:
            Dictionary with transaction details.

        Raises:
            Exception: If insufficient credits.
        """
        if not Config.ENABLE_CREDIT_SYSTEM:
            return {"status": "disabled"}

        # ATOMIC UPDATE + RETURN OLD DOC (Bank-Grade Shield)
        result = self.db.users.find_one_and_update(
            {"_id": ObjectId(user_id), "credits": {"$gte": amount}},
            {
                "$inc": {"credits": -amount, "totalCreditsUsed": amount},
                "$currentDate": {"updatedAt": True}
            },
            return_document=ReturnDocument.BEFORE
        )

        if not result:
            current_balance = self.get_user_credits(user_id)
            raise Exception(
                f"Insufficient credits. Required: {amount}, Available: {current_balance}"
            )

        balance_before = int(result.get("credits", 0))
        balance_after = balance_before - amount

        # Log Transaction (Audit Trail) - Using timezone-aware datetime
        # Log Transaction (Audit Trail) - Schema matching existing system
        now = datetime.datetime.now(datetime.timezone.utc)
        transaction = {
            "type": "USAGE",
            "amount": -amount,  # Negative for deductions
            "balance": balance_after,
            "description": f"Used {amount} credits for {service}: {reference_id}",
            "resourceId": reference_id,
            "userId": ObjectId(user_id),
            "createdAt": now,
            "updatedAt": now
        }

        tx_result = self.db.credit_transactions.insert_one(transaction)

        logger.info(
            "%s charged %d credits to user %s. New balance: %d",
            service, amount, user_id, balance_after
        )

        return {
            "success": True,
            "transaction_id": str(tx_result.inserted_id),
            "amount_deducted": amount,
            "balance_after": balance_after
        }


credits = CreditService()
