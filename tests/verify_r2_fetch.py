import sys
import os
from io import BytesIO
from PIL import Image
from dotenv import load_dotenv

# Load .env file
load_dotenv()

# Add root directory to sys.path to find 'app'
sys.path.append(os.getcwd())

from app.controllers.page_controller import PageController
from app.services.s3_service import S3Service

def test_direct_fetch():
    print("--- VERIFICATION: Testing Direct R2 Fetch (Standalone) ---")
    
    ctrl = PageController()
    s3 = S3Service()
    
    # Test URL from user logs
    test_url = "https://media.xelta.ai/uploads/2026-01-31/output/073100_panel_01.png"
    print(f"Testing URL: {test_url}")
    
    # 1. Test Key Extraction
    key = ctrl._extract_r2_key(test_url)
    print(f"Extracted Key: {key}")
    
    if key == "uploads/2026-01-31/output/073100_panel_01.png":
        print("✅ Key extraction SUCCESS!")
    else:
        print(f"❌ Key extraction FAILED: {key}")
        
    # 2. Test Direct Fetch
    print("Fetching from R2...")
    data = s3.get_object_bytes(key)
    
    if data:
        print(f"✅ SUCCESS: Fetched {len(data)} bytes directly from R2!")
        try:
            img = Image.open(BytesIO(data))
            print(f"✅ Image validated: {img.format} {img.size}")
        except Exception as e:
            print(f"❌ Image validation failed: {e}")
    else:
        print(f"❌ FAILURE: Could not fetch object bytes for key: {key}")
        print("Note: This might fail if R2 keys/env vars are not correct in current environment.")

if __name__ == "__main__":
    test_direct_fetch()
