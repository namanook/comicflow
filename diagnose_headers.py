import os
import requests
import json
from dotenv import load_dotenv

# Load .env file (same as main app)
load_dotenv()

# Setup exactly like credit_service.py
USER_AGENT = "xelta-internal-credit-service/1.0"
INTERNAL_KEY = os.getenv("INTERNAL_SERVICE_KEY", "test-key-123")

def test_headers_outbound():
    print("--- DIAGNOSTIC: Outbound Header Check ---")
    print(f"Using Key: {INTERNAL_KEY[:5]}...")
    
    # Target: httpbin.org which echoes back headers it received
    url = "https://httpbin.org/headers"
    
    headers = {
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
        "X-Internal-Service": "credit-service",
        "x-internal-key": INTERNAL_KEY.strip()
    }
    
    print(f"Sending to: {url}")
    print(f"Sent Headers:\n{json.dumps(headers, indent=2)}\n")
    
    try:
        response = requests.get(url, headers=headers, timeout=10)
        print(f"Response Status: {response.status_code}")
        
        if response.status_code == 200:
            received_headers = response.json().get("headers", {})
            print("--- RECEIVED BY REMOTE SERVER ---")
            print(json.dumps(received_headers, indent=2))
            
            # Check for any casing variation
            found = False
            for k in received_headers.keys():
                if k.lower() == "x-internal-key":
                    found = True
                    break
            
            if found:
                print("\n✅ SUCCESS: Header transmitted successfully!")
                print("Conclusion: Your server sends the header correctly.")
                print("The issue is at the RECEIVING end (pmt.xelta.ai) stripping the header.")
            else:
                print("\n❌ FAILURE: Header was stripped in transit!")
        else:
            print(f"Error checking headers: {response.text}")
            
    except Exception as e:
        print(f"Exception: {e}")

if __name__ == "__main__":
    test_headers_outbound()
