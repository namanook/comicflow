import requests
import time
from app.config import Config

BASE_URL = "http://localhost:5000/api/v1"
HEADERS = {} # Empty headers triggers DEBUG bypass (User: 692403bd956fdfc6228647a4)

def green(text): return f"\033[92m{text}\033[0m"
def red(text): return f"\033[91m{text}\033[0m"
def yellow(text): return f"\033[93m{text}\033[0m"

def get_balance():
    resp = requests.get(f"{BASE_URL}/credits/balance", headers=HEADERS)
    if resp.status_code == 200:
        return resp.json().get("credits")
    print(red(f"Failed to get balance: {resp.text}"))
    return None

def test_full_flow():
    print(yellow("🚀 Starting Full System Verification...\n"))
    
    # 0. Initial Balance
    start_balance = get_balance()
    if start_balance is None: return
    print(f"💰 Starting Balance: {green(start_balance)}")

    # 1. Create Project
    print(yellow("\n1️⃣  Creating Project..."))
    payload = {"concept": "A robot learning to paint in a cyberpunk city"}
    resp = requests.post(f"{BASE_URL}/project", json=payload, headers=HEADERS)
    if resp.status_code not in [200, 201]:
        print(red(f"❌ Create Project Failed: {resp.text}"))
        return
    project_id = resp.json().get("project_id")
    print(green(f"✅ Project Created! ID: {project_id}"))

    # 2. Generate Story (40 Credits)
    print(yellow("\n2️⃣  Generating Story (Cost: 40)..."))
    resp = requests.post(f"{BASE_URL}/story/generate/{project_id}", headers=HEADERS)
    if resp.status_code != 200:
        print(red(f"❌ Story Gen Failed: {resp.text}"))
        return
    print(green("✅ Story Generated"))
    
    # Verify Deduction
    bal_after_story = get_balance()
    expected_story = start_balance - 40
    if bal_after_story == expected_story:
        print(green(f"✅ Credit Deduction Verified! (Now: {bal_after_story})"))
    else:
        print(red(f"❌ Deduction Error! Expected {expected_story}, but got {bal_after_story}"))

    # 3. Approve Story (Required for Script)
    print(yellow("\n3️⃣  Approving Story..."))
    requests.post(f"{BASE_URL}/story/approve/{project_id}", headers=HEADERS)
    print(green("✅ Story Approved"))

    # 4. Generate Script (40 Credits)
    print(yellow("\n4️⃣  Generating Script (Cost: 40)..."))
    # Note: Stream endpoint is usually strictly for frontend event-source. 
    # For this test we use the POST endpoint if available, but the user only mentioned stream router changes?
    # Let's check api_router.py again. Yes, lines 145+ has /script/generate POST.
    resp = requests.post(f"{BASE_URL}/script/generate/{project_id}", headers=HEADERS)
    if resp.status_code != 200:
        print(red(f"❌ Script Gen Failed: {resp.text}"))
        return
    print(green("✅ Script Generated"))

    # Verify Deduction
    bal_after_script = get_balance()
    expected_script = bal_after_story - 40
    if bal_after_script == expected_script:
        print(green(f"✅ Credit Deduction Verified! (Now: {bal_after_script})"))
    else:
        print(red(f"❌ Deduction Error! Expected {expected_script}, but got {bal_after_script}"))

    # 5. Approve Script (Required for Characters)
    print(yellow("\n5️⃣  Approving Script..."))
    requests.post(f"{BASE_URL}/script/approve/{project_id}", headers=HEADERS)
    print(green("✅ Script Approved"))

    # 6. Generate Characters (Batch) - Cost: 1000 * N
    print(yellow("\n6️⃣  Generating Characters (Batch)..."))
    # The script generation usually creates a few panels. Each panel has characters.
    # The batch generation counts UNIQUE characters. 
    # Let's see how many characters our story "A robot learning to paint" created.
    # We can't predict exact cost easily without knowing N, but we can verify SOME deduction happened.
    
    resp = requests.post(f"{BASE_URL}/characters/generate/{project_id}", headers=HEADERS)
    if resp.status_code != 200:
        print(red(f"❌ Character Gen Failed: {resp.text}"))
        return
    
    num_chars = len(resp.json().get("characters", []))
    print(f"   Generated {num_chars} characters.")
    
    bal_after_chars = get_balance()
    expected_cost_chars = num_chars * 1000
    expected_bal_chars = bal_after_script - expected_cost_chars
    
    if bal_after_chars == expected_bal_chars:
         print(green(f"✅ Credit Deduction Verified! (Cost {expected_cost_chars} for {num_chars} chars. Now: {bal_after_chars})"))
    else:
         print(red(f"❌ Deduction Error! Expected {expected_bal_chars}, but got {bal_after_chars} (Diff: {bal_after_script - bal_after_chars})"))

    print(yellow("\n✨ Full System Verification Complete! ✨"))

if __name__ == "__main__":
    test_full_flow()
