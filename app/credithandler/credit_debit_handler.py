import time
import re
import logging
from typing import Dict, Any

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.services.session import SessionLocal
from app.models.user_credit_balance import UserCreditBalance
from app.models.credit_transaction import CreditTransaction

logger = logging.getLogger(__name__)


# ===============================
# Hardcoded error codes
# ===============================
CREDIT_ERROR = {
    "INVALID_PARAMS": "INVALID_PARAMS",
    "INSUFFICIENT_CREDITS": "INSUFFICIENT_CREDITS",
    "INTERNAL_ERROR": "INTERNAL_ERROR",
}


# ===============================
# Credit / Debit Service
# Handles usage-based debit with
# ledger + balance table
# ===============================
def credit_debit_service(input_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Debit credits atomically:
    - Validate payload
    - Lock balance row
    - Insert immutable ledger entry
    - Update cached balance
    """

    logger.debug(
        "input from credit handler service (write operation): %s", input_data
    )

    # -------------------------------
    # Normalize payload
    # -------------------------------
    user_id = input_data.get("userId")
    resource_type = input_data.get("resourceType")
    resource_id = input_data.get("resourceId")
    
    # Logic for task/job identification
    description = input_data.get("description", "")
    match = re.search(r"task ([a-z0-9-]+)", description, re.I) if description else None
    job_id = input_data.get("jobId") or (match.group(1) if match else f"usage_{resource_id}")

    # Handle amount/cost
    if input_data.get("type") == "USAGE":
        raw_amount = input_data.get("amount")
        if not isinstance(raw_amount, (int, float)) or raw_amount >= 0:
            return {"success": False, "error": CREDIT_ERROR["INVALID_PARAMS"]}
        cost = abs(int(raw_amount))
    else:
        cost = input_data.get("cost")

    # -------------------------------
    # Basic validation
    # -------------------------------
    if not all([user_id, job_id, resource_type, resource_id, cost]) or cost <= 0:
        return {"success": False, "error": CREDIT_ERROR["INVALID_PARAMS"]}

    # Idempotency reference (deterministic for the same task attempt)
    reference_id = input_data.get("reference_id") or f"{job_id}:{resource_type}:{resource_id}"

    # RE-TRY LOOP for high concurrency deadlocks
    max_retries = 3
    for attempt in range(max_retries):
        session = SessionLocal()
        try:
            with session.begin():
                # 1️⃣ Check for existing transaction (Idempotency)
                existing_tx = session.query(CreditTransaction).filter_by(
                    reference_id=reference_id, 
                    reason="usage"
                ).first()
                
                if existing_tx:
                    logger.info(f"Duplicate debit attempt for ref {reference_id}. Skipping.")
                    return {
                        "success": True, 
                        "userId": user_id, 
                        "remainingCredits": existing_tx.balance_after,
                        "duplicate": True
                    }

                # 2️⃣ FIND OR CREATE BALANCE ROW (LOCKED)
                balance_row = (
                    session.query(UserCreditBalance)
                    .filter(UserCreditBalance.user_id == user_id)
                    .with_for_update()
                    .one_or_none()
                )

                if not balance_row:
                    balance_row = UserCreditBalance(user_id=user_id, balance=0, version=0)
                    session.add(balance_row)
                    session.flush()

                # 3️⃣ INSUFFICIENT CHECK
                if balance_row.balance < cost:
                    return {"success": False, "error": CREDIT_ERROR["INSUFFICIENT_CREDITS"]}

                new_balance = balance_row.balance - cost

                # 4️⃣ INSERT LEDGER ENTRY (IMMUTABLE)
                ledger = CreditTransaction(
                    user_id=user_id,
                    reason="usage",
                    credits=cost,
                    direction="debit",
                    reference_id=reference_id,
                    source="Comic Flow",
                    balance_after=new_balance,
                    tx_metadata={
                        "jobId": job_id,
                        "resourceType": resource_type,
                        "resourceId": resource_id,
                        "attempt": attempt
                    },
                )
                session.add(ledger)

                # 5️⃣ UPDATE BALANCE (Optimistic + Pessimistic lock combined)
                balance_row.balance = new_balance
                # SQLAlchemy handles version_id_col automatically based on model config

            return {
                "success": True,
                "userId": user_id,
                "remainingCredits": new_balance,
            }

        except SQLAlchemyError as err:
            logger.warning(f"Database error on attempt {attempt+1}: {str(err)}")
            if attempt < max_retries - 1:
                time.sleep(0.1 * (attempt + 1)) # Backoff
                continue
            logger.exception("Credit debit permanently failed after retries")
            return {"success": False, "error": CREDIT_ERROR["INTERNAL_ERROR"]}
        finally:
            session.close()
