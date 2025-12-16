"""
Test all critical endpoints to identify errors
"""
import requests
import json
import time

BASE_URL = "http://localhost:5000"

def test_create_project():
    """Test project creation"""
    print("\n1️⃣ Testing Project Creation...")
    try:
        response = requests.post(f"{BASE_URL}/api/v1/project", json={
            "user_id": "test_user_001",
            "concept": "A mouse discovers a magical cheese factory"
        }, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            print(f"   ✅ Project created: {data.get('project_id')}")
            return data.get('project_id')
        else:
            print(f"   ❌ Failed: {response.status_code} - {response.text}")
            return None
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return None

def test_story_generation(project_id):
    """Test story generation via REST fallback"""
    print("\n2️⃣ Testing Story Generation (REST)...")
    try:
        response = requests.post(f"{BASE_URL}/api/v1/story/generate/{project_id}", timeout=60)
        if response.status_code == 200:
            data = response.json()
            story = data.get('story', '')
            print(f"   ✅ Story generated: {len(story)} characters")
            print(f"   Preview: {story[:100]}...")
            return True
        else:
            print(f"   ❌ Failed: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False

def test_story_approval(project_id):
    """Test story approval"""
    print("\n3️⃣ Testing Story Approval...")
    try:
        response = requests.post(f"{BASE_URL}/api/v1/story/approve/{project_id}", timeout=10)
        if response.status_code == 200:
            print(f"   ✅ Story approved")
            return True
        else:
            print(f"   ❌ Failed: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False

def test_script_generation(project_id):
    """Test script generation"""
    print("\n4️⃣ Testing Script Generation (REST)...")
    try:
        response = requests.post(f"{BASE_URL}/api/v1/script/generate/{project_id}", timeout=120)
        if response.status_code == 200:
            data = response.json()
            panels = data.get('panels', [])
            print(f"   ✅ Script generated: {len(panels)} panels")
            return True
        else:
            print(f"   ❌ Failed: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False

def test_script_approval(project_id):
    """Test script approval"""
    print("\n5️⃣ Testing Script Approval...")
    try:
        response = requests.post(f"{BASE_URL}/api/v1/script/approve/{project_id}", timeout=10)
        if response.status_code == 200:
            print(f"   ✅ Script approved")
            return True
        else:
            print(f"   ❌ Failed: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False

def test_character_generation(project_id):
    """Test character generation"""
    print("\n6️⃣ Testing Character Generation...")
    try:
        response = requests.post(f"{BASE_URL}/api/v1/characters/generate/{project_id}", timeout=180)
        if response.status_code == 200:
            data = response.json()
            characters = data.get('characters', [])
            print(f"   ✅ Characters generated: {len(characters)}")
            if len(characters) > 0:
                char = characters[0]
                print(f"   Character: {char.get('name')}")
                print(f"   Image URL: {char.get('image_url', 'MISSING')}")
                print(f"   Thumb URL: {char.get('thumb_url', 'MISSING')}")
            return True
        else:
            print(f"   ❌ Failed: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False

def verify_database(project_id):
    """Verify database state"""
    print("\n7️⃣ Verifying Database State...")
    try:
        from app.services.mongo_service import MongoService
        mongo = MongoService()
        project = mongo.get_project(project_id)
        
        print(f"\n   📊 Database Verification:")
        print(f"   Story length: {len(project.get('story', ''))} chars")
        print(f"   Script panels: {len(project.get('script', []))}")
        print(f"   Characters: {len(project.get('characters', []))}")
        
        # Check for required fields
        issues = []
        if not project.get('story'):
            issues.append("❌ Story is EMPTY")
        else:
            print(f"   ✅ Story: Present")
            
        if not project.get('script'):
            issues.append("❌ Script is EMPTY")
        else:
            print(f"   ✅ Script: {len(project.get('script'))} panels")
            
        chars = project.get('characters', [])
        if not chars:
            issues.append("❌ Characters array is EMPTY")
        else:
            print(f"   ✅ Characters: {len(chars)} generated")
            # Check if images have URLs
            for char in chars:
                if not char.get('image_url'):
                    issues.append(f"❌ Character '{char.get('name')}' missing image_url")
                if not char.get('thumb_url'):
                    issues.append(f"❌ Character '{char.get('name')}' missing thumb_url")
        
        if issues:
            print("\n   ⚠️ ISSUES FOUND:")
            for issue in issues:
                print(f"   {issue}")
            return False
        else:
            print("\n   ✅ All database fields are properly populated!")
            return True
            
    except Exception as e:
        print(f"   ❌ Error accessing database: {e}")
        return False

def main():
    print("🔍 COMPREHENSIVE ENDPOINT TEST")
    print("=" * 50)
    
    # Test full flow
    project_id = test_create_project()
    if not project_id:
        print("\n❌ FAILED: Cannot create project. Stopping tests.")
        return
    
    if not test_story_generation(project_id):
        print("\n❌ FAILED: Story generation failed. Stopping tests.")
        return
    
    if not test_story_approval(project_id):
        print("\n⚠️ Story approval failed, but continuing...")
    
    if not test_script_generation(project_id):
        print("\n❌ FAILED: Script generation failed. Stopping tests.")
        return
    
    if not test_script_approval(project_id):
        print("\n⚠️ Script approval failed, but continuing...")
    
    if not test_character_generation(project_id):
        print("\n❌ FAILED: Character generation failed.")
    
    # Final verification
    verify_database(project_id)
    
    print("\n" + "=" * 50)
    print("🎬 Test complete! Check results above.")

if __name__ == "__main__":
    main()
