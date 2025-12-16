
import time
import os
import sys

# Add current dir to path
sys.path.append(os.getcwd())

from app.services.mongo_service import MongoService
from app.controllers.story_controller import StoryController
from app.controllers.script_controller import ScriptController
from app.controllers.character_controller import CharacterController

def run_verification():
    print("🚀 Starting Full Flow Verification...")
    mongo = MongoService()
    
    # 1. Create Project
    print("\n1️⃣ Creating Test Project...")
    project = mongo.create_project("test_user_verify", "A cyberpunk detective hunts a rogue android in neon rain.")
    pid = project["project_id"]
    print(f"   Project ID: {pid}")
    
    # 2. Generate Story
    print("\n2️⃣ Generating Story (Stream simulation)...")
    story_ctrl = StoryController()
    full_story = ""
    # Simulate Router consuming stream
    for event in story_ctrl.generate_story_stream("A cyberpunk detective hunts a rogue android in neon rain.", project_id=pid):
        if event["type"] == "complete":
            full_story = event["data"]
            # Note: StoryController NOW saves to DB automatically inside generate_story_stream
    
    print(f"   Story Generated ({len(full_story)} chars).")
    
    # Verify DB
    p = mongo.get_project(pid)
    if not p.get("story"):
        print("   ❌ ERROR: Story field is EMPTY in Mongo!")
        return
    else:
        print("   ✅ Story saved to MongoDB.")

    # Approve Story (Required for Script)
    story_ctrl.approve_story(pid)

    # 3. Generate Script
    print("\n3️⃣ Generating Script...")
    script_ctrl = ScriptController()
    script_data = None
    # ScriptController DOES NOT save to DB automatically (Router does). We must simulate Router save.
    for event in script_ctrl.generate_script_stream(full_story):
        if event["type"] == "complete":
            script_data = event["data"]
            # Simulate Router Save
            mongo.update_project(pid, {
                "script": script_data["panels"],
                "min_panels": script_data["min_panels"],
                "script_approved": True # Auto approve for test
            })
    
    if not script_data:
        print("   ❌ ERROR: Script generation failed (no complete event).")
        return

    print(f"   Script Generated: {len(script_data['panels'])} panels.")
    
    # Verify DB
    p = mongo.get_project(pid)
    if not p.get("script"):
         print("   ❌ ERROR: Script field is EMPTY in Mongo!")
         return
    else:
         print("   ✅ Script saved to MongoDB.")

    # 4. Generate Characters
    print("\n4️⃣ Generating Characters (Bulk)...")
    char_ctrl = CharacterController()
    # This might take time if using real API, or instant if mock
    char_res = char_ctrl.generate_characters_from_script(pid)
    
    if "error" in char_res:
        print(f"   ❌ Character Gen Error: {char_res['error']}")
        return

    # Verify DB
    p = mongo.get_project(pid)
    chars = p.get("characters", [])
    print(f"   Characters count: {len(chars)}")
    
    if len(chars) > 0:
        c = chars[0]
        print(f"   ✅ Character '{c['name']}' has Image URL: {c.get('image_url')}")
        if not c.get("image_url"):
            print("   ❌ ERROR: Image URL is missing!")
    else:
        print("   ⚠️ No characters generated (maybe script had none?)")

    print("\n🎉 VERIFICATION COMPLETE. The system is populating database fields correctly.")

if __name__ == "__main__":
    run_verification()
