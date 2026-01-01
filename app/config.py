import os
from dataclasses import dataclass

@dataclass
class Config:
    MONGO_URI: str = os.getenv("MONGO_URI")
    MONGO_DB: str = os.getenv("MONGO_DB", "comic_gen")
    AUTH_MONGO_DB: str = os.getenv("AUTH_MONGO_DB", "xelta-dev")

    
    # Cloudflare R2 Storage
    R2_ENDPOINT: str = os.getenv("R2_ENDPOINT")
    R2_ACCESS_KEY: str = os.getenv("R2_ACCESS_KEY")
    R2_SECRET_KEY: str = os.getenv("R2_SECRET_KEY")
    R2_BUCKET: str = os.getenv("R2_BUCKET")
    R2_PUBLIC_URL: str = os.getenv("R2_PUBLIC_URL")
    
    # BytePlus AI
    BYTEPLUS_API_KEY: str = os.getenv("BYTEPLUS_API_KEY")
    BYTEPLUS_MODEL_SCRIPT: str = os.getenv("BYTEPLUS_MODEL_SCRIPT", "seed-1.6-250915")
    BYTEPLUS_MODEL_IMAGE: str = os.getenv("BYTEPLUS_MODEL_IMAGE", "seedream-4.0")
    DEBUG: bool = os.getenv("DEBUG", "True").lower() == "true"

    # Credit System Settings
    ENABLE_CREDIT_SYSTEM: bool = os.getenv("ENABLE_CREDIT_SYSTEM", "false").lower() == "true"
    COST_STORY: int = int(os.getenv("COST_STORY", 40))
    COST_SCRIPT: int = int(os.getenv("COST_SCRIPT", 40))
    COST_IMAGE: int = int(os.getenv("COST_IMAGE", 1000))

    @staticmethod
    def validate() -> bool:
        required = [
            ("MONGO_URI", Config.MONGO_URI),
            ("MONGO_DB", Config.MONGO_DB),
            ("R2_ENDPOINT", Config.R2_ENDPOINT),
            ("R2_ACCESS_KEY", Config.R2_ACCESS_KEY),
            ("R2_SECRET_KEY", Config.R2_SECRET_KEY),
            ("R2_BUCKET", Config.R2_BUCKET),
        ]
        # BytePlus is optional - will use mocks if not provided
        missing = [name for name, val in required if not val]
        if missing:
            print(f"❌ Missing required env vars: {', '.join(missing)}")
            return False
        
        if not Config.R2_PUBLIC_URL:
            print("⚠️  R2_PUBLIC_URL not set - using pre-signed URLs (valid 7 days)")
        
        if not Config.BYTEPLUS_API_KEY:
            print("⚠️  BytePlus API key not set - using mock AI responses")
        
        return True
