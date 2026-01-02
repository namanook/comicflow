from typing import Dict, Any, List
import threading
from app.services.mongo_service import MongoService
from app.services.byteplus_service import BytePlusService
from app.services.s3_service import S3Service
from app.models.project import ComicCharacter
from app.services.credit_service import credits
from app.config import Config

class CharacterController:
    def __init__(self):
        self.mongo = MongoService()
        self.byteplus = BytePlusService()
        self.s3 = S3Service()

    def generate_characters_from_script(self, project_id: str, user_id: str = None) -> Dict[str, Any]:
        """Generate ALL characters from the approved script"""
        project = self.mongo.get_project(project_id)
        
        # Check if script is approved
        if not project.get("script_approved", False):
            return {"error": "Script must be approved before generating characters"}
            
        script = project.get("script", [])
        
        # Extract UNIQUE character names only (exclude off-panel, narrator, etc.)
        all_chars = []
        for panel in script:
            chars = panel.get("characters", [])
            all_chars.extend(chars)
        
        # Get unique characters, filter out off-panel variations
        unique_chars = []
        seen = set()
        for char in all_chars:
            # Normalize name: remove "off-panel", parentheses, etc.
            normalized = char.lower().strip()
            normalized = normalized.replace("(off-panel)", "").replace("off-panel", "").strip()
            normalized = normalized.split("(")[0].strip()  # Remove anything in parentheses
            
            if normalized and normalized not in seen and normalized not in ["narrator", "narration", "none"]:
                seen.add(normalized)
                unique_chars.append(char.strip())
        
        print(f"Unique characters to generate: {unique_chars}")
        characters: List[ComicCharacter] = []

        for name in unique_chars:
            prompt = f"{name} comic book character, full body, clear colors"
            img_bytes = self.byteplus.generate_character_image(name, prompt)
            image_url, thumb_url = self.s3.upload_image_bytes(img_bytes, category="output", filename=name)
            char = ComicCharacter(
                character_id=name,
                name=name,
                prompt=prompt,
                palette={},  # hex colors later if needed
                image_url=image_url,
                thumb_url=thumb_url
            )
            characters.append(char.__dict__)
            
            # --- CREDIT DEDUCTION (BATCH) ---
            if user_id and Config.ENABLE_CREDIT_SYSTEM:
                try:
                    credits.deduct_credits_and_log(
                        user_id=user_id,
                        amount=Config.COST_IMAGE,
                        service="Character Generation (Batch)",
                        reference_id=f"{project_id}_{name}",
                        metadata={"character_name": name}
                    )
                except Exception as ce:
                    print(f"⚠️ Credit deduction failed for character {name}: {ce}")

        self.mongo.update_project(project_id, {
            "characters": characters,
            "characters_approved": False,
            "status": "characters_pending_approval"
        })
        self.mongo.append_chat(project_id, {
            "role": "assistant",
            "content": "Characters generated from script.",
            "step": "characters",
            "attachments": [{"type": "character", "items": characters}]
        })
        return {"project_id": project_id, "characters": characters}

    def extract_and_create_placeholders(self, project_id: str) -> Dict[str, Any]:
        """Extract characters and create placeholders without generating images"""
        project = self.mongo.get_project(project_id)
        if not project.get("script_approved", False):
            return {"error": "Script must be approved before generating characters"}
            
        script = project.get("script", [])
        
        # Extract UNIQUE character names
        all_chars = []
        for panel in script:
            chars = panel.get("characters", [])
            all_chars.extend(chars)
        
        unique_chars = []
        seen = set()
        for char in all_chars:
            normalized = char.lower().strip()
            normalized = normalized.replace("(off-panel)", "").replace("off-panel", "").strip()
            normalized = normalized.split("(")[0].strip()
            if normalized and normalized not in seen and normalized not in ["narrator", "narration", "none"]:
                seen.add(normalized)
                unique_chars.append(char.strip())
        
        characters: List[ComicCharacter] = []
        existing_chars = project.get("characters", [])
        
        for name in unique_chars:
            # Check if already exists
            existing = next((c for c in existing_chars if c["character_id"] == name), None)
            if existing:
                characters.append(existing)
            else:
                # Create placeholder
                char = ComicCharacter(
                    character_id=name,
                    name=name,
                    prompt=f"{name} comic book character, full body, clear colors",
                    palette={},
                    image_url="", # Placeholder
                    thumb_url=""
                )
                characters.append(char.__dict__)
        
        self.mongo.update_project(project_id, {"characters": characters})
        return {"project_id": project_id, "characters": characters}

    def regenerate_character(self, project_id: str, character_id: str, custom_prompt: str = None, user_id: str = None) -> Dict[str, Any]:
        """Start async generation for a single character"""
        
        # 1. Update DB status
        project = self.mongo.get_project(project_id)
        chars = project.get("characters", [])
        
        target_idx = None
        for idx, c in enumerate(chars):
            if c["character_id"] == character_id:
                target_idx = idx
                chars[idx]["status"] = "generating"
                chars[idx]["error"] = None
                break
                
        if target_idx is None:
            return {"error": "character_not_found"}
            
        self.mongo.update_project(project_id, {"characters": chars})
        
        # 2. Start Thread
        thread = threading.Thread(
            target=self._regenerate_character_task,
            args=(project_id, character_id, custom_prompt, user_id)
        )
        thread.start()
        
        return {"status": "generating", "message": "Character generation started"}

    def _regenerate_character_task(self, project_id: str, character_id: str, custom_prompt: str, user_id: str = None):
        """Background task for single character generation/regeneration"""
        try:
            mongo = MongoService()
            s3 = S3Service()
            byteplus = BytePlusService()
            
            project = mongo.get_project(project_id)
            chars = project.get("characters", [])
            
            target = None
            for c in chars:
                if c["character_id"] == character_id:
                    target = c
                    break
            
            if not target:
                return

            # Use custom prompt if provided, otherwise use existing
            prompt = custom_prompt if custom_prompt else target["prompt"]
            
            print(f"Generating character {character_id}...")
            img_bytes = byteplus.generate_character_image(character_id, prompt)
            image_url, thumb_url = s3.upload_image_bytes(img_bytes, category="output", filename=character_id)
            
            # Update DB with successful results
            project = mongo.get_project(project_id) 
            chars = project.get("characters", [])
            
            for idx, c in enumerate(chars):
                if c["character_id"] == character_id:
                    chars[idx]["image_url"] = image_url
                    chars[idx]["thumb_url"] = thumb_url
                    chars[idx]["prompt"] = prompt
                    chars[idx]["status"] = "complete"
                    chars[idx]["error"] = None
                    break
            
            mongo.update_project(project_id, {"characters": chars})

            # --- CREDIT DEDUCTION (SUCCESS ONLY) ---
            if user_id and Config.ENABLE_CREDIT_SYSTEM:
                try:
                    credits.deduct_credits_and_log(
                        user_id=user_id,
                        amount=Config.COST_IMAGE,
                        service="Character Regeneration (Async)",
                        reference_id=f"{project_id}_{character_id}",
                        metadata={"character_id": character_id}
                    )
                except Exception as ce:
                    print(f"⚠️ Credit deduction failed for character {character_id}: {ce}")
            
            print(f"✅ Character {character_id} complete")

        except Exception as e:
            print(f"❌ Character gen failed: {e}")
            try:
                mongo = MongoService()
                project = mongo.get_project(project_id)
                chars = project.get("characters", [])
                for idx, c in enumerate(chars):
                    if c["character_id"] == character_id:
                         chars[idx]["status"] = "error"
                         chars[idx]["error"] = str(e)
                mongo.update_project(project_id, {"characters": chars})
            except:
                pass

    def get_character_status(self, project_id: str, character_id: str) -> Dict[str, Any]:
        """Check status of a specific character generation"""
        project = self.mongo.get_project(project_id)
        chars = project.get("characters", [])
        for c in chars:
            if c["character_id"] == character_id:
                return {
                    "character_id": character_id,
                    "status": c.get("status", "unknown"),
                    "image_url": c.get("image_url"),
                    "error": c.get("error"),
                    "character": c
                }
        return {"error": "Not found"}

    def approve_characters(self, project_id: str) -> Dict[str, Any]:
        """Lock all characters - no more regeneration allowed"""
        self.mongo.update_project(project_id, {
            "characters_approved": True,
            "status": "characters_approved"
        })
        return {"project_id": project_id, "approved": True}
