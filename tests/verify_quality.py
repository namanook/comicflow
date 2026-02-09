import sys
import os
from dotenv import load_dotenv

# Load .env file
load_dotenv()

# Add root directory to sys.path to find 'app'
sys.path.append(os.getcwd())

from app.controllers.story_controller import StoryController
from app.controllers.script_controller import ScriptController
from app.services.byteplus_service import BytePlusService

def verify_quality():
    print("--- VERIFICATION: Story & Script quality ---")
    
    story_ctrl = StoryController()
    byteplus = BytePlusService()
    
    concept = "A lonely robot on Mars discovers a small green plant in a crater, leading to a mission of survival and friendship with an Earth explorer."
    print(f"Testing Concept: {concept}")
    
    # 1. Test Story Generation (Word Count)
    print("\nGenerating Story...")
    # Using the non-streaming method for simplicity in verification
    if not byteplus.client:
        print("⚠️ BytePlus SDK not active, using fallback logic.")
        return
        
    completion = byteplus.client.chat.completions.create(
        model=byteplus.model_script,
        messages=[
            {"role": "system", "content": "You are a master storyteller. Expand the concept into 200-250 words with depth."},
            {"role": "user", "content": concept}
        ]
    )
    story = completion.choices[0].message.content.strip()
    word_count = len(story.split())
    
    print(f"Story Length: {word_count} words")
    if 180 <= word_count <= 300: # Allowing some margin
        print("✅ Story Length: SUCCESS (approx 200-250 words)")
    else:
        print(f"❌ Story Length: OUTSIDE TARGET ({word_count} words)")
        
    # 2. Test Script Generation (Panel Count)
    print("\nGenerating Script...")
    script_result = byteplus.generate_script(story)
    panels = script_result.get("panels", [])
    panel_count = len(panels)
    
    print(f"Panel Count: {panel_count}")
    if panel_count == 8:
        print("✅ Panel Count: SUCCESS (8 panels)")
    else:
        print(f"❌ Panel Count: FAILED ({panel_count} panels)")

if __name__ == "__main__":
    verify_quality()
