"""Controller for character generation and management."""
import logging
import threading
from typing import Any, Dict, List, Optional, Set

from app.config import Config
from app.models.project import ComicCharacter
from app.services.byteplus_service import BytePlusService
from app.services.credit_service import credits
from app.services.mongo_service import MongoService
from app.services.s3_service import S3Service
from concurrent.futures import ThreadPoolExecutor, as_completed

logger = logging.getLogger("comic_flow.character_controller")

# Characters to exclude from generation
EXCLUDED_CHARACTERS: Set[str] = {"narrator", "narration", "none", ""}


class CharacterController:
    """Controller for managing comic character generation."""

    def __init__(self) -> None:
        """Initialize character controller with required services."""
        self.mongo = MongoService()
        self.byteplus = BytePlusService()
        self.s3 = S3Service()

    def generate_characters_from_script(
        self, project_id: str, user_id: Optional[str] = None, auth_token: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate ALL characters from the approved script.

        Args:
            project_id: The project ID.
            user_id: Optional user ID for credit deduction.

        Returns:
            Dictionary with project_id and characters list.
        """
        project = self.mongo.get_project(project_id)

        if not project.get("script_approved", False):
            return {"error": "Script must be approved before generating characters"}

        script = project.get("script", [])
        unique_chars = self._extract_unique_characters(script)
        
        if not unique_chars:
            return {"project_id": project_id, "characters": []}

        # 1. Upfront Credit Check
        total_cost = len(unique_chars) * Config.COST_IMAGE
        if user_id and Config.ENABLE_CREDIT_SYSTEM:
            if not credits.check_credits(user_id, total_cost, auth_token=auth_token):
                return {
                    "error": f"Insufficient credits. Need {total_cost} credits for {len(unique_chars)} characters.",
                    "required": total_cost
                }
            logger.info("Credit check passed. Proceeding with async generation (Cost: %s)", total_cost)

        # 2. Set Status & Placeholders (Optional: create placeholders if UI needs them)
        # For now, just setting status
        self.mongo.update_project(project_id, {"status": "generating_characters"})

        # 3. Start Background Thread
        import threading
        thread = threading.Thread(
            target=self._generate_characters_background_task,
            args=(project_id, unique_chars, user_id, auth_token)
        )
        thread.start()

        return {
            "project_id": project_id,
            "status": "generating",
            "message": f"Started generating {len(unique_chars)} characters in background",
            "characters_count": len(unique_chars)
        }

    def _generate_characters_background_task(self, project_id: str, unique_chars: List[str], user_id: str, auth_token: Optional[str] = None):
        """Background task for parallel character generation."""
        logger.info("Starting background character generation for %s", project_id)
        characters: List[Dict[str, Any]] = []
        
        # Re-instantiate services for thread safety if needed (though they seem stateless/singleton)
        # Using self.s3, self.byteplus is usually fine if client is thread-safe OR if we create new ones.
        # Let's use self since they are initialized in __init__
        
        try:
            with ThreadPoolExecutor(max_workers=5) as executor:
                # Create a future for each character
                future_to_char = {
                    executor.submit(self._generate_single_character, project_id, name, user_id, auth_token): name
                    for name in unique_chars
                }
                
                for future in as_completed(future_to_char):
                    name = future_to_char[future]
                    try:
                        char_data = future.result()
                        characters.append(char_data)
                    except Exception as exc:
                        logger.error("Character generation failed for %s: %s", name, exc)
                        # Handle partial failure? Append a placeholder error char?
                        # For now, we skip.

            self._save_characters_to_project(project_id, characters)
            logger.info("Background character generation complete for %s", project_id)
            
        except Exception as e:
            logger.error("Fatal error in background character generation: %s", e)
            # Update project status to error
            self.mongo.update_project(project_id, {
                "status": "error",
                "error": f"Character generation failed: {str(e)}"
            })

    def _extract_unique_characters(self, script: List[Dict]) -> List[str]:
        """Extract unique character names from script."""
        seen: Set[str] = set()
        unique_chars: List[str] = []

        for panel in script:
            for char in panel.get("characters", []):
                normalized = self._normalize_character_name(char)
                if normalized and normalized not in seen and normalized not in EXCLUDED_CHARACTERS:
                    seen.add(normalized)
                    unique_chars.append(char.strip())

        return unique_chars

    @staticmethod
    def _normalize_character_name(name: str) -> str:
        """Normalize character name for deduplication."""
        normalized = name.lower().strip()
        normalized = normalized.replace("(off-panel)", "").replace("off-panel", "").strip()
        normalized = normalized.split("(")[0].strip()
        return normalized

    def _generate_single_character(
        self, project_id: str, name: str, user_id: Optional[str], auth_token: Optional[str] = None
    ) -> Dict[str, Any]:
        """Generate a single character and handle credits."""
        prompt = f"{name} comic book character, full body, clear colors"
        img_bytes = self.byteplus.generate_character_image(name, prompt)
        image_url, thumb_url = self.s3.upload_image_bytes(
            img_bytes, category="output", filename=name
        )

        char = ComicCharacter(
            character_id=name,
            name=name,
            prompt=prompt,
            palette={},
            image_url=image_url,
            thumb_url=thumb_url
        )

        self._deduct_character_credits(project_id, name, user_id, auth_token=auth_token)
        return char.__dict__

    def _deduct_character_credits(
        self, project_id: str, character_name: str, user_id: Optional[str], auth_token: Optional[str] = None
    ) -> None:
        """Deduct credits for character generation."""
        if not user_id or not Config.ENABLE_CREDIT_SYSTEM:
            return

        try:
            credits.deduct_credits_and_log(
                user_id=user_id,
                amount=Config.COST_IMAGE,
                service="Character Generation (Batch)",
                resource_type="image_generation",
                reference_id=f"{project_id}_{character_name}",
                metadata={"character_name": character_name},
                auth_token=auth_token
            )
        except Exception as err:
            logger.warning("Credit deduction failed for character %s: %s", character_name, err)

    def _save_characters_to_project(
        self, project_id: str, characters: List[Dict[str, Any]]
    ) -> None:
        """Save characters to project and add chat message."""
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

    def extract_and_create_placeholders(self, project_id: str) -> Dict[str, Any]:
        """Extract characters and create placeholders without generating images."""
        project = self.mongo.get_project(project_id)

        if not project.get("script_approved", False):
            return {"error": "Script must be approved before generating characters"}

        script = project.get("script", [])
        unique_chars = self._extract_unique_characters(script)
        existing_chars = project.get("characters", [])

        characters: List[Dict[str, Any]] = []
        for name in unique_chars:
            existing = next(
                (c for c in existing_chars if c["character_id"] == name), None
            )
            if existing:
                characters.append(existing)
            else:
                char = ComicCharacter(
                    character_id=name,
                    name=name,
                    prompt=f"{name} comic book character, full body, clear colors",
                    palette={},
                    image_url="",
                    thumb_url=""
                )
                characters.append(char.__dict__)

        self.mongo.update_project(project_id, {"characters": characters})
        return {"project_id": project_id, "characters": characters}

    def regenerate_character(
        self,
        project_id: str,
        character_id: str,
        custom_prompt: Optional[str] = None,
        user_id: Optional[str] = None,
        auth_token: Optional[str] = None
    ) -> Dict[str, Any]:
        """Start async generation for a single character."""
        project = self.mongo.get_project(project_id)
        chars = project.get("characters", [])

        target_idx = self._find_character_index(chars, character_id)
        if target_idx is None:
            return {"error": "character_not_found"}

        chars[target_idx]["status"] = "generating"
        chars[target_idx]["error"] = None
        self.mongo.update_project(project_id, {"characters": chars})

        thread = threading.Thread(
            target=self._regenerate_character_task,
            args=(project_id, character_id, custom_prompt, user_id, auth_token)
        )
        thread.start()

        return {"status": "generating", "message": "Character generation started"}

    @staticmethod
    def _find_character_index(
        chars: List[Dict[str, Any]], character_id: str
    ) -> Optional[int]:
        """Find character index in list."""
        for idx, char in enumerate(chars):
            if char["character_id"] == character_id:
                return idx
        return None

    def _regenerate_character_task(
        self,
        project_id: str,
        character_id: str,
        custom_prompt: Optional[str],
        user_id: Optional[str] = None,
        auth_token: Optional[str] = None
    ) -> None:
        """Background task for single character generation/regeneration."""
        try:
            self._execute_character_regeneration(
                project_id, character_id, custom_prompt, user_id, auth_token
            )
        except Exception as err:
            logger.error("Character gen failed: %s", err)
            self._mark_character_error(project_id, character_id, str(err))

    def _execute_character_regeneration(
        self,
        project_id: str,
        character_id: str,
        custom_prompt: Optional[str],
        user_id: Optional[str],
        auth_token: Optional[str] = None
    ) -> None:
        """Execute the actual character regeneration."""
        mongo = MongoService()
        s3 = S3Service()
        byteplus = BytePlusService()

        project = mongo.get_project(project_id)
        chars = project.get("characters", [])

        target = next(
            (c for c in chars if c["character_id"] == character_id), None
        )
        if not target:
            return

        prompt = custom_prompt if custom_prompt else target["prompt"]

        logger.info("Generating character %s...", character_id)
        img_bytes = byteplus.generate_character_image(character_id, prompt)
        image_url, thumb_url = s3.upload_image_bytes(
            img_bytes, category="output", filename=character_id
        )

        # Update DB with successful results
        project = mongo.get_project(project_id)
        chars = project.get("characters", [])

        for idx, char in enumerate(chars):
            if char["character_id"] == character_id:
                chars[idx].update({
                    "image_url": image_url,
                    "thumb_url": thumb_url,
                    "prompt": prompt,
                    "status": "complete",
                    "error": None
                })
                break

        mongo.update_project(project_id, {"characters": chars})
        self._deduct_character_credits(project_id, character_id, user_id, auth_token=auth_token)
        logger.info("Character %s complete", character_id)

    def _mark_character_error(
        self, project_id: str, character_id: str, error_msg: str
    ) -> None:
        """Mark character as having an error."""
        try:
            mongo = MongoService()
            project = mongo.get_project(project_id)
            chars = project.get("characters", [])

            for idx, char in enumerate(chars):
                if char["character_id"] == character_id:
                    chars[idx]["status"] = "error"
                    chars[idx]["error"] = error_msg
                    break

            mongo.update_project(project_id, {"characters": chars})
        except Exception as update_err:
            logger.error("Failed to update error status: %s", update_err)

    def get_character_status(
        self, project_id: str, character_id: str
    ) -> Dict[str, Any]:
        """Check status of a specific character generation."""
        project = self.mongo.get_project(project_id)
        chars = project.get("characters", [])

        for char in chars:
            if char["character_id"] == character_id:
                return {
                    "character_id": character_id,
                    "status": char.get("status", "unknown"),
                    "image_url": char.get("image_url"),
                    "error": char.get("error"),
                    "character": char
                }

        return {"error": "Not found"}

    def approve_characters(self, project_id: str) -> Dict[str, Any]:
        """Lock all characters - no more regeneration allowed."""
        self.mongo.update_project(project_id, {
            "characters_approved": True,
            "status": "characters_approved"
        })
        return {"project_id": project_id, "approved": True}
