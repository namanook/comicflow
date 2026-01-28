"""
Credit Service (Direct DB Mode)
No external API calls.
Uses local DB (SQLAlchemy) + credit_debit_service.
"""

import logging
from typing import Optional, Dict, Any

from app.services.session import SessionLocal
from app.models.user_credit_balance import UserCreditBalance
from app.credithandler.credit_debit_handler import credit_debit_service
from app.utils.redis_client import redis_client
from app.config import Config

logger = logging.getLogger("comic_flow.credit_service")


class CreditService:
    """
    Direct credit service:
    - Read balance from DB
    - Debit using credit_debit_service
    """

    # -------------------------------
    # GET USER BALANCE (DB SOURCE)
    # -------------------------------
    def get_user_credits(self, user_id: str, auth_token: Optional[str] = None) -> int:
        if not Config.ENABLE_CREDIT_SYSTEM:
            return 10**12  # effectively unlimited

        session = SessionLocal()
        try:
            row = (
                session.query(UserCreditBalance)
                .filter(UserCreditBalance.user_id == user_id)
                .one_or_none()
            )

            if not row:
                return 0

            return int(row.balance)

        except Exception:
            logger.exception("Failed to fetch user credits")
            return 0

        finally:
            session.close()

    # -------------------------------
    # CHECK CREDITS
    # -------------------------------
    def check_credits(
        self,
        user_id: str,
        required_amount: int,
        auth_token: Optional[str] = None,  # kept for compatibility
    ) -> bool:
        if not Config.ENABLE_CREDIT_SYSTEM:
            return True

        balance = self.get_user_credits(user_id)
        return balance >= required_amount

    # -------------------------------
    # DEBIT CREDITS (AFTER TASK)
    # -------------------------------
    def deduct_credits_and_log(
        self,
        user_id: str,
        amount: int,
        service: str,
        reference_id: str,
        metadata: Optional[Dict[str, Any]] = None,
        resource_type: str = "image_generation",
        auth_token: Optional[str] = None,  # compatibility
    ) -> Dict[str, Any]:
        """
        Debit credits directly using DB transaction.
        This replaces POST /credits-debits API call.
        """

        if not Config.ENABLE_CREDIT_SYSTEM:
            return {"status": "disabled"}

        payload = {
            "type": "USAGE",
            "userId": user_id,
            "amount": -abs(amount),  # MUST be negative
            "resourceType": resource_type,
            "resourceId": reference_id,
            "description": f"task {reference_id}",
            "metadata": metadata or {},
        }

        try:
            result = credit_debit_service(payload)

            if not result.get("success"):
                return {
                    "status": "failed",
                    "error": result.get("error"),
                }

            # ✅ Clear Redis Cache on MUST balance change
            try:
                cache_key = f"user:credits:{user_id}"
                redis_client.delete(cache_key)
                logger.debug(f"Redis cache cleared for user: {user_id}")
            except Exception as re:
                logger.warning(f"Redis cache clearing failed: {re}")

            return {
                "success": True,
                "status": "success",
                "amount_deducted": amount,
                "balance_after": result.get("remainingCredits"),
                "userId": result.get("userId"),
            }

        except Exception as e:
            # IMPORTANT: do not break main flow if debit fails
            logger.critical(
                "CRITICAL: Credit debit failed for user %s: %s",
                user_id,
                e,
            )
            return {
                "status": "failed_but_succeeded",
                "error": str(e),
            }


# Singleton (same as before)
credits = CreditService()