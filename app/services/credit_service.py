"""
Credit Service for External API.
Handles credit balance checks and deductions via external Credit API.
"""
import logging
import requests
from typing import Dict, Any, Optional

from app.config import Config

logger = logging.getLogger(__name__)

# Maximum retries for API calls
MAX_RETRIES = 3
REQUEST_TIMEOUT = 10  # seconds


class CreditService:
    """Service wrapper for credit operations (backward compatibility)."""
    
    def get_user_credits(self, user_id: str, auth_token: Optional[str] = None) -> int:
        """Get user credits (wrapper for get_user_balance)."""
        try:
            result = get_user_balance(user_id, auth_token=auth_token)
            return int(result.get("data", {}).get("balance", 0))
        except Exception as e:
            logger.error(f"Failed to get credits for user {user_id}: {e}")
            return 0 # Return 0 on error so check fails gracefully
            
    def check_credits(self, user_id: str, required_amount: int, auth_token: Optional[str] = None) -> bool:
        """Check if user has enough credits."""
        if not Config.ENABLE_CREDIT_SYSTEM:
            return True
        balance = self.get_user_credits(user_id, auth_token=auth_token)
        return balance >= required_amount
        
    def deduct_credits_and_log(
        self,
        user_id: str,
        amount: int,
        service: str,
        reference_id: str,
        metadata: Optional[Dict[str, Any]] = None,
        auth_token: Optional[str] = None
    ) -> Dict[str, Any]:
        """Deduct credits (wrapper for deduct_credits)."""
        if not Config.ENABLE_CREDIT_SYSTEM:
            return {"status": "disabled"}
            
        desc = f"Used {amount} credits for {service}"
        result = deduct_credits(user_id, amount, desc, reference_id, auth_token=auth_token)
        
        # Format result to match expected schema
        data = result.get("data", {})
        return {
            "success": True,
            "amount_deducted": amount,
            "balance_after": data.get("balance")
        }


def _make_request_with_retry(
    method: str,
    url: str,
    token: Optional[str] = None,
    **kwargs
) -> requests.Response:
    """
    Make HTTP request with retry logic.
    
    Args:
        method: HTTP method (GET, POST, etc.)
        url: Request URL
        token: Optional JWT token for Authorization header
        **kwargs: Additional request arguments
        
    Returns:
        Response object
        
    Raises:
        Exception if all retries fail
    """
    last_error = None
    
    # Default headers
    headers = kwargs.pop('headers', {})
    if 'User-Agent' not in headers:
        headers['User-Agent'] = 'ComicFlow-API/1.0'
    
    # Add Authorization header if token is provided
    if token:
        if token.startswith('Bearer '):
            headers['Authorization'] = token
        else:
            headers['Authorization'] = f"Bearer {token}"
    
    for attempt in range(MAX_RETRIES):
        try:
            response = requests.request(
                method,
                url,
                headers=headers,
                timeout=REQUEST_TIMEOUT,
                **kwargs
            )
            return response
        except requests.RequestException as e:
            last_error = e
            logger.warning(
                "[CREDIT_SERVICE] Attempt %d/%d failed: %s",
                attempt + 1, MAX_RETRIES, str(e)
            )
    
    raise Exception(f"Request failed after {MAX_RETRIES} attempts: {last_error}")


def get_user_balance(user_id: str, auth_token: Optional[str] = None) -> Dict[str, Any]:
    """
    Get user's current credit balance from external API.
    
    Args:
        user_id: User identifier from JWT
        auth_token: Optional JWT token if calling outside request context
        
    Returns:
        {
            'ok': True,
            'data': {
                'userId': '...',
                'balance': 19900,
                'version': 2
            },
            'source': 'db'
        }
        
    Raises:
        Exception if API call fails
    """
    if not Config.CREDIT_SERVICE_BASE_URL:
        raise Exception("CREDIT_SERVICE_BASE_URL not configured")
    
    url = f"{Config.CREDIT_SERVICE_BASE_URL}/api/users/{user_id}/Real-credits"
    
    token = auth_token
    if not token:
        try:
            from flask import g
            token = getattr(g, 'user_token', None)
        except RuntimeError:
            token = None
    
    try:
        response = _make_request_with_retry("GET", url, token=token)
        
        if response.status_code == 200:
            result = response.json()
            if result.get("ok"):
                balance = result.get("data", {}).get("balance", 0)
                logger.info(
                    "[CREDIT_SERVICE] ✅ Balance for user %s: %d",
                    user_id, balance
                )
                return result
            else:
                error_msg = result.get("message", "Unknown error")
                raise Exception(f"Failed to get balance: {error_msg}")
        else:
            error_msg = response.text
            try:
                error_data = response.json()
                error_msg = error_data.get("message", error_msg)
            except ValueError:
                pass
            raise Exception(f"Failed to get balance: {error_msg}")
            
    except Exception as e:
        logger.error("[CREDIT_SERVICE] ❌ Error getting balance: %s", str(e))
        raise


def deduct_credits(
    user_id: str,
    amount: int,
    description: str,
    resource_id: Optional[str] = None,
    auth_token: Optional[str] = None
) -> Dict[str, Any]:
    """
    Deduct credits from user account via external API.
    
    Args:
        user_id: User identifier from JWT
        amount: Amount to deduct (Positive integer expected, converted to negative for API)
        description: Transaction description
        resource_id: Optional resource ID for the transaction
        auth_token: Optional JWT token if calling outside request context
        
    Returns:
        {
            'ok': True,
            'data': {
                'balance': 18900,
                'transactionId': '...'
            }
        }
        
    Raises:
        Exception if API call fails
    """
    if not Config.CREDIT_SERVICE_BASE_URL:
        raise Exception("CREDIT_SERVICE_BASE_URL not configured")
    
    # Updated Endpoint: /api/users/credits/debit
    url = f"{Config.CREDIT_SERVICE_BASE_URL}/api/users/credits/debit"
    
    # Updated Payload Structure based on documentation
    payload = {
        "type": "USAGE",
        "amount": -abs(amount),  # Amount must be negative
        "resourceType": "comic-generation", # Fixed resource type
        "resourceId": resource_id or "unknown",
        "userId": user_id,
        "description": description # Optional logging field? Not in spec but good to keep if API ignores unknown fields
    }
    
    logger.info(
        "[CREDIT_SERVICE] Deducting %d credits for user: %s",
        amount, user_id
    )
    
    token = auth_token
    if not token:
        try:
            from flask import g
            token = getattr(g, 'user_token', None)
        except RuntimeError:
            token = None
    
    try:
        response = _make_request_with_retry(
            "POST",
            url,
            json=payload,
            token=token,
            headers={"Content-Type": "application/json"}
        )
        
        if response.status_code == 200:
            result = response.json()
            # Response format: { "success": true, "userId": "...", "remainingCredits": 18564 }
            if result.get("success") or result.get("ok"):
                new_balance = result.get("remainingCredits") or result.get("data", {}).get("balance", 0)
                logger.info(
                    "[CREDIT_SERVICE] ✅ Deducted %d credits. New balance: %d",
                    amount, new_balance
                )
                return {
                    "ok": True, 
                    "data": {
                        "balance": new_balance
                    }
                }
            else:
                error_msg = result.get("message", "Unknown error")
                raise Exception(f"Failed to deduct credits: {error_msg}")
        else:
            error_msg = response.text
            try:
                error_data = response.json()
                error_msg = error_data.get("message", error_msg)
            except ValueError:
                pass
            raise Exception(f"Failed to deduct credits: {error_msg}")
            
    except Exception as e:
        logger.error("[CREDIT_SERVICE] ❌ Error deducting credits: %s", str(e))
        raise


# Singleton instance for backward compatibility
credits = CreditService()
