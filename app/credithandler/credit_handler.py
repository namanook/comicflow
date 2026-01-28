from typing import Dict, Any, Optional
import logging

from app.models.user_credit_balance import UserCreditBalance
from app.credithandler.credit_debit_handler import credit_debit_service
from app.utils.redis_client import redis_client
from app.services.session import SessionLocal

logger = logging.getLogger(__name__)


# ===============================
# Hardcoded error codes
# ===============================
CREDIT_ERROR = {
    "INVALID_PARAMS": "INVALID_PARAMS",
    "INSUFFICIENT_CREDITS": "INSUFFICIENT_CREDITS",
    "BALANCE_NOT_FOUND": "BALANCE_NOT_FOUND",
    "INTERNAL_ERROR": "INTERNAL_ERROR",
}


# ===============================
# GET user real credit balance
# (DB = source of truth)
# ===============================
def get_user_real_credit_controller(user_id: Optional[str]) -> Dict[str, Any]:
    if not user_id:
        return {
            "ok": False,
            "error": CREDIT_ERROR["INVALID_PARAMS"],
            "message": "userId is required",
        }

    session = SessionLocal()
    try:
        balance_row = (
            session.query(UserCreditBalance)
            .filter(UserCreditBalance.user_id == user_id)
            .one_or_none()
        )

        if not balance_row:
            return {
                "ok": False,
                "error": CREDIT_ERROR["BALANCE_NOT_FOUND"],
                "message": "User credit balance not found",
            }

        return {
            "ok": True,
            "data": {
                "userId": balance_row.user_id,
                "balance": balance_row.balance,
                "version": balance_row.version,
                "updatedAt": balance_row.updated_at,
            },
            "source": "db",
        }

    except Exception as err:
        logger.exception("Get user credits error")
        return {
            "ok": False,
            "error": CREDIT_ERROR["INTERNAL_ERROR"],
            "message": "Internal server error",
        }
    finally:
        session.close()


# ===============================
# CREDIT / DEBIT controller
# ===============================
def credits_debits(payload: Dict[str, Any]) -> Dict[str, Any]:
    try:
        logger.debug("payload from credit handler: %s", payload)

        result = credit_debit_service(payload)

        logger.debug("result from credit handler: %s", result)

        # ✅ SUCCESS CASE
        if result and result.get("success") is True:
            user_id = result.get("userId") or payload.get("userId")

            if user_id:
                cache_key = f"user:credits:{user_id}"
                try:
                    redis_client.delete(cache_key)
                    logger.debug("Redis cache invalidated: %s", cache_key)
                except Exception:
                    # Redis failure should NEVER break business flow
                    logger.exception("Redis cache invalidation failed")

            return result

        # ❌ BUSINESS ERROR CASES
        error_code = result.get("error") if isinstance(result, dict) else None

        if error_code == CREDIT_ERROR["INVALID_PARAMS"]:
            return {
                "success": False,
                "error": CREDIT_ERROR["INVALID_PARAMS"],
                "message": "Invalid request payload",
            }

        if error_code == CREDIT_ERROR["INSUFFICIENT_CREDITS"]:
            return {
                "success": False,
                "error": CREDIT_ERROR["INSUFFICIENT_CREDITS"],
                "message": "Insufficient credits",
            }

        if error_code == CREDIT_ERROR["BALANCE_NOT_FOUND"]:
            return {
                "success": False,
                "error": CREDIT_ERROR["BALANCE_NOT_FOUND"],
                "message": "User credit balance not found",
            }

        return {
            "success": False,
            "error": CREDIT_ERROR["INTERNAL_ERROR"],
            "message": "Internal server error",
        }

    except Exception:
        logger.exception("credits_debits crash")
        return {
            "success": False,
            "error": CREDIT_ERROR["INTERNAL_ERROR"],
            "message": "Unexpected error",
        }