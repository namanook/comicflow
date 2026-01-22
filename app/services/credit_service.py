"""
Credit Service for External Xelta API.
Handles credit balance checks and deductions via external internal Credit API.
"""
import logging
import os
import requests
from typing import Dict, Any, Optional

from app.config import Config

logger = logging.getLogger("comic_flow.credit_service")

# Default settings as per implementation guide
USER_AGENT = "internal-credit-client/1.0"
REQUEST_TIMEOUT = 30  # seconds

def _get_headers() -> Dict[str, str]:
    """Get headers required for Credit Service API as per guide."""
    headers = {
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
    }
    
    internal_key = Config.INTERNAL_SERVICE_KEY
    if not internal_key:
        logger.error("[CREDIT_SERVICE] INTERNAL_SERVICE_KEY is not set in environment")
        raise RuntimeError("INTERNAL_SERVICE_KEY is not set")
    
    # Guide specifies x-internal-key must be lowercase
    headers["x-internal-key"] = internal_key.strip()
    return headers

def get_user_balance(user_id: str) -> Dict[str, Any]:
    """
    Get user's current credit balance from internal credits API.
    Endpoint: GET /service/users/credit-balance
    """
    if not Config.CREDIT_SERVICE_BASE_URL:
        raise RuntimeError("CREDIT_SERVICE_BASE_URL not configured")
    
    url = f"{Config.CREDIT_SERVICE_BASE_URL.rstrip('/')}/service/users/credit-balance"
    
    try:
        # Guide specifies using params for GET, not JSON body
        params = {"userId": user_id}
        
        logger.debug("[CREDIT_SERVICE] Fetching balance for user: %s", user_id)
        response = requests.get(
            url,
            params=params,
            headers=_get_headers(),
            timeout=REQUEST_TIMEOUT
        )
        response.raise_for_status()
        
        result = response.json()
        logger.info("[CREDIT_SERVICE] ✅ Balance for user %s: %s", user_id, result.get("data", {}).get("balance"))
        return result
        
    except requests.exceptions.HTTPError as e:
        logger.error("[CREDIT_SERVICE] ❌ HTTP Error %s: %s", e.response.status_code, response.text)
        raise
    except Exception as e:
        logger.error("[CREDIT_SERVICE] ❌ Error getting balance: %s", str(e))
        raise

def deduct_credits_api(
    user_id: str,
    amount: int,
    resource_type: str,
    resource_id: str
) -> Dict[str, Any]:
    """
    Deduct credits from user account via internal credits API.
    Endpoint: POST /service/users/credits-debits
    """
    if not Config.CREDIT_SERVICE_BASE_URL:
        raise RuntimeError("CREDIT_SERVICE_BASE_URL not configured")
    
    url = f"{Config.CREDIT_SERVICE_BASE_URL.rstrip('/')}/service/users/credits-debits"
    
    # Payload as per implementation guide
    payload = {
        "type": "USAGE",
        "userId": user_id,
        "amount": -abs(amount),  # CRITICAL: Must be negative for debit
        "resourceType": resource_type,
        "resourceId": resource_id
        # Note: description field is NOT included per guide
    }
    
    logger.info(
        "[CREDIT_SERVICE] Deducting %d credits for user %s (Type: %s, ID: %s)",
        amount, user_id, resource_type, resource_id
    )
    
    try:
        response = requests.post(
            url,
            json=payload,
            headers=_get_headers(),
            timeout=REQUEST_TIMEOUT
        )
        response.raise_for_status()
        
        result = response.json()
        logger.info(
            "[CREDIT_SERVICE] ✅ Deducted %d credits. Remaining: %s",
            amount, result.get("remainingCredits")
        )
        return result
        
    except requests.exceptions.HTTPError as e:
        status_code = e.response.status_code
        if status_code == 402:
            logger.warning("[CREDIT_SERVICE] ⚠️ Insufficient credits for user %s", user_id)
        elif status_code == 401 or status_code == 403:
            logger.error("[CREDIT_SERVICE] ❌ Auth failed for Credit Service - check INTERNAL_SERVICE_KEY")
        
        logger.error("[CREDIT_SERVICE] ❌ HTTP Error %s: %s", status_code, response.text)
        raise
    except Exception as e:
        logger.error("[CREDIT_SERVICE] ❌ Error deducting credits: %s", str(e))
        raise

class CreditService:
    """Wrapper class to maintain backward compatibility with existing controllers."""
    
    def get_user_credits(self, user_id: str, auth_token: Optional[str] = None) -> int:
        """Get user credits (backward compatibility)."""
        try:
            result = get_user_balance(user_id)
            # Response structure matches guide: result['data']['balance']
            return int(result.get("data", {}).get("balance", 0))
        except Exception as e:
            logger.error("[CREDIT_SERVICE] Failed to get user credits: %s", e)
            return 0
            
    def check_credits(self, user_id: str, required_amount: int, auth_token: Optional[str] = None) -> bool:
        """Check if user has enough credits (backward compatibility)."""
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
        metadata: Optional[Dict[str, Any]] = None,
        resource_type: str = "comic_generation",
        auth_token: Optional[str] = None
    ) -> Dict[str, Any]:
        """Deduct credits (backward compatibility wrapper for deduct_credits_api)."""
        if not Config.ENABLE_CREDIT_SYSTEM:
            return {"success": True, "status": "disabled"}
            
        try:
            # Guide uses resource_type and resource_id
            result = deduct_credits_api(
                user_id=user_id,
                amount=amount,
                resource_type=resource_type,
                resource_id=reference_id
            )
            
            return {
                "success": True,
                "amount_deducted": amount,
                "remaining_credits": result.get("remainingCredits"),
                "transaction_id": result.get("transactionId")
            }
        except Exception as e:
            logger.error("[CREDIT_SERVICE] Deduction failed: %s", e)
            return {"success": False, "error": str(e)}

# Singleton instance
credits = CreditService()
