"""
Credit Service for Comic Flow API.
Handles credit checks and deductions via External Credit Service API.
Implementation follows the "Credit Service API - Python Implementation Guide".
"""
import os
import time
import requests
import logging
from typing import Optional, Dict, Any

from app.config import Config

logger = logging.getLogger("comic_flow.credit_service")

# Default settings as per implementation guide
USER_AGENT = "Mozilla/5.0 (compatible; ComicFlowBackend/1.0; +http://comicflow.ai)"
REQUEST_TIMEOUT = 30  # seconds

def _get_headers() -> Dict[str, str]:
    """
    Get headers required for Credit Service API.
    Follows strict internal service authentication requirements.
    """
    internal_key = Config.INTERNAL_SERVICE_KEY
    if not internal_key:
        logger.error("INTERNAL_SERVICE_KEY is not set")
        raise RuntimeError("Credit service authentication key not configured")
    
    return {
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
        "X-Internal-Key": internal_key.strip(),      # Standard from guide
        "internal-service-key": internal_key.strip() # Fallback for mismatch
    }

def _make_request(method: str, url: str, params: dict = None, json: dict = None) -> requests.Response:
    """
    Helper to make HTTP requests with required headers and retry logic.
    Identical to PhotoGPT implementation.
    """
    headers = _get_headers()
    
    # Simple retry logic (3 attempts)
    for attempt in range(3):
        try:
            response = requests.request(
                method, 
                url, 
                headers=headers, 
                params=params, 
                json=json, 
                timeout=REQUEST_TIMEOUT
            )
            return response
        except requests.RequestException as e:
            logger.warning(f"[CREDIT_SERVICE] Attempt {attempt+1}/3 failed: {e}")
            if attempt == 2: # Last attempt
                logger.error(f"[CREDIT_SERVICE] Network error ({method} {url}): {e}")
                raise Exception("Credit service unavailable after retries")
            time.sleep(1) # Wait 1s before retry
            
    raise Exception("Credit service unavailable")

def get_user_balance(user_id: str) -> Dict[str, Any]:
    """
    Get user balance.
    Endpoint: GET /service/users/credit-balance
    """
    if not Config.CREDIT_SERVICE_BASE_URL:
        logger.error("CREDIT_SERVICE_BASE_URL not configured")
        raise RuntimeError("Server configuration error")
    
    base_url = Config.CREDIT_SERVICE_BASE_URL.rstrip('/')
    url = f"{base_url}/service/users/credit-balance"
    logger.info(f"[CREDIT_SERVICE] Fetching balance from: {url}")
    
    # Required: userId in query params (as per guide)
    params = {"userId": user_id}
    
    try:
        response = _make_request("GET", url, params=params)
        response.raise_for_status()
    except requests.exceptions.HTTPError as e:
        status_code = e.response.status_code
        if status_code == 401:
            logger.error("[CREDIT_SERVICE] Unauthorized - check INTERNAL_SERVICE_KEY")
        elif status_code == 402:
            # Although GET balance shouldn't usually return 402, we follow doc's error handling
            logger.error("[CREDIT_SERVICE] Insufficient credits retrieved during balance check")
        elif status_code == 403:
            logger.error("[CREDIT_SERVICE] Forbidden - check key or Cloudflare")
        else:
            logger.error(f"[CREDIT_SERVICE] HTTP Error {status_code}: {e.response.text}")
        raise

    try:
        data = response.json()
        if not data.get("ok"):
             raise ValueError(f"Response not OK: {data.get('message')}")
        return data
    except (ValueError, KeyError, TypeError) as e:
        logger.error(f"[CREDIT_SERVICE] Invalid response format: {response.text}")
        raise

class CreditService:
    """Wrapper class to integrate with Comic Flow controllers."""
    
    def get_user_credits(self, user_id: str, auth_token: Optional[str] = None) -> int:
        """Get user credits (Backward compatible)."""
        try:
            result = get_user_balance(user_id)
            return int(result['data']['balance'])
        except Exception as e:
            logger.error(f"[CREDIT_SERVICE] Failed to get user credits: {e}")
            return 0
            
    def check_credits(self, user_id: str, required_amount: int, auth_token: Optional[str] = None) -> bool:
        """Check if user has enough credits."""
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
        resource_type: str = "image_generation",
        auth_token: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Deduct credits.
        Endpoint: POST /service/users/credits-debits
        """
        if not Config.ENABLE_CREDIT_SYSTEM:
            return {"status": "disabled"}

        base_url = Config.CREDIT_SERVICE_BASE_URL.rstrip('/')
        url = f"{base_url}/service/users/credits-debits"
        
        # Payload matching the Python Implementation Guide
        payload = {
            "type": "USAGE",
            "userId": user_id,
            "amount": -abs(amount),  # Critical: Must be negative for debit
            "resourceType": resource_type,
            "resourceId": reference_id
        }
        
        try:
            response = _make_request("POST", url, json=payload)
            response.raise_for_status()
            
            result = response.json()
            # Success response as per Snippet requirements
            return {
                "success": True,
                "status": "success" if result.get("success") else "failed", 
                "amount_deducted": result.get("creditsDeducted", amount),
                "balance_after": result.get("remainingCredits", "unknown"),
                "transaction_id": result.get("transactionId")
            }
            
        except requests.exceptions.HTTPError as e:
            status_code = e.response.status_code
            logger.error(f"[CREDIT_SERVICE] Deduction failed for user {user_id}: {e.response.text}")
            
            # Match PhotoGPT logic: return failed status but let controller handle flow
            return {"status": "failed", "error": f"HTTP {status_code}: {e.response.text}"}
            
        except Exception as e:
            logger.critical(f"CRITICAL: Failed to deduct credits for {user_id}. Error: {e}")
            return {"status": "failed_but_succeeded", "error": str(e)}

# Singleton instance
credits = CreditService()
