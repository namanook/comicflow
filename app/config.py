"""Application configuration loaded from environment variables."""
import logging
import os
from typing import List, Optional

logger = logging.getLogger("comic_flow.config")


class Config:
    """Configuration class for Comic Flow API."""

    # MongoDB
    MONGO_URI: Optional[str] = os.getenv("MONGO_URI")
    MONGO_DB: str = os.getenv("MONGO_DB", "comic_gen")
    AUTH_MONGO_DB: str = os.getenv("AUTH_MONGO_DB", "xelta")

    # Postgres Database (SQLAlchemy)
    DATABASE_URL: Optional[str] = os.getenv("DATABASE_URL")

    # Cloudflare R2 Storage
    R2_ENDPOINT: Optional[str] = os.getenv("R2_ENDPOINT")
    R2_ACCESS_KEY: Optional[str] = os.getenv("R2_ACCESS_KEY")
    R2_SECRET_KEY: Optional[str] = os.getenv("R2_SECRET_KEY")
    R2_BUCKET: Optional[str] = os.getenv("R2_BUCKET")
    R2_PUBLIC_URL: Optional[str] = os.getenv("R2_PUBLIC_URL")

    # BytePlus AI
    BYTEPLUS_API_KEY: Optional[str] = os.getenv("BYTEPLUS_API_KEY")
    BYTEPLUS_MODEL_SCRIPT: str = os.getenv("BYTEPLUS_MODEL_SCRIPT", "seed-1.6-250915")
    BYTEPLUS_MODEL_IMAGE: str = os.getenv("BYTEPLUS_MODEL_IMAGE", "seedream-4.0")
    DEBUG: bool = os.getenv("DEBUG", "True").lower() == "true"

    # CORS Security - must be set in .env
    ALLOWED_ORIGINS: List[str] = [
        origin.strip()
        for origin in os.getenv("ALLOWED_ORIGINS", "").split(",")
        if origin.strip()
    ]

    # Credit System Settings
    ENABLE_CREDIT_SYSTEM: bool = os.getenv("ENABLE_CREDIT_SYSTEM", "false").lower() == "true"
    COST_STORY: int = int(os.getenv("COST_STORY", "40"))
    COST_SCRIPT: int = int(os.getenv("COST_SCRIPT", "40"))
    COST_IMAGE: int = int(os.getenv("COST_IMAGE", "1000"))
    CREDIT_SERVICE_BASE_URL: Optional[str] = os.getenv("CREDIT_SERVICE_BASE_URL")
    INTERNAL_SERVICE_KEY: Optional[str] = os.getenv("INTERNAL_SERVICE_KEY")

    @staticmethod
    def validate() -> bool:
        """Validate that all required configuration is present."""
        required = [
            ("MONGO_URI", Config.MONGO_URI),
            ("MONGO_DB", Config.MONGO_DB),
            ("R2_ENDPOINT", Config.R2_ENDPOINT),
            ("R2_ACCESS_KEY", Config.R2_ACCESS_KEY),
            ("R2_SECRET_KEY", Config.R2_SECRET_KEY),
            ("R2_BUCKET", Config.R2_BUCKET),
            ("DATABASE_URL", Config.DATABASE_URL),
        ]

        missing = [name for name, val in required if not val]
        if missing:
            logger.error("Missing required env vars: %s", ", ".join(missing))
            return False

        if not Config.R2_PUBLIC_URL:
            logger.warning("R2_PUBLIC_URL not set - using pre-signed URLs (valid 7 days)")

        if not Config.BYTEPLUS_API_KEY:
            logger.warning("BytePlus API key not set - using mock AI responses")

        if Config.ENABLE_CREDIT_SYSTEM:
            credit_vars = [
                ("CREDIT_SERVICE_BASE_URL", Config.CREDIT_SERVICE_BASE_URL),
                ("INTERNAL_SERVICE_KEY", Config.INTERNAL_SERVICE_KEY),
            ]
            missing_credits = [name for name, val in credit_vars if not val]
            if missing_credits:
                logger.error("Credit system enabled but missing required vars: %s", ", ".join(missing_credits))
                return False

        return True
